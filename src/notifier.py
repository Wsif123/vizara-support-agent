import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


_PROVIDERS = {"formspree", "resend"}


def _provider() -> str:
    provider = os.getenv("NOTIFY_PROVIDER", "formspree").strip().lower()
    return provider if provider in _PROVIDERS else "formspree"


def _provider_env(provider: str) -> str:
    return "RESEND_API_KEY" if provider == "resend" else "NOTIFY_FORMSPREE_URL"


def _configured(provider: str) -> bool:
    return bool(os.getenv(_provider_env(provider), "").strip())


def notifier_configured() -> bool:
    from dotenv import load_dotenv

    load_dotenv()
    return _configured(_provider())


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _recipient_summary(to: list[str]) -> str:
    summary = f"to {to[0]}"
    if len(to) > 1:
        summary += f"; cc {', '.join(to[1:])}"
    return summary


def _send_formspree(
    session_id: str, question: str, customer_email: str, to: list[str]
) -> bool:
    formspree_url = os.getenv("NOTIFY_FORMSPREE_URL", "").strip()
    if not formspree_url:
        print(
            f"[notifier] formspree: NOTIFY_FORMSPREE_URL is not set; "
            f"escalation not emailed (session {session_id})"
        )
        return False

    timestamp = _utc_timestamp()
    fields = {
        "subject": "Bot escalation — needs human",
        "_replyto": customer_email,
        "Customer Email": customer_email,
        "Session": session_id,
        "Message": question,
        "Timestamp": timestamp,
        "Notify To": to[0],
    }
    if len(to) > 1:
        fields["_cc"] = ",".join(to[1:])
    data = urllib.parse.urlencode(fields).encode()
    recipients = _recipient_summary(to)

    try:
        req = urllib.request.Request(formspree_url, data=data, method="POST")
        req.add_header("User-Agent", "Vizara-Support-Agent/1.0")
        req.add_header("Accept", "application/json, text/plain, */*")
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status == 200:
                print(
                    f"[notifier] formspree: escalation sent for session "
                    f"{session_id} ({recipients})"
                )
                return True
            print(
                f"[notifier] formspree: escalation failed for session "
                f"{session_id} ({recipients}): status {resp.status}: "
                f"{body[:2000]}"
            )
            return False
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(
            f"[notifier] formspree: escalation failed for session "
            f"{session_id} ({recipients}): HTTP {e.code}: {body[:2000]}"
        )
        return False
    except Exception as e:
        print(
            f"[notifier] formspree: escalation failed for session "
            f"{session_id} ({recipients}): {e}"
        )
        return False


def _send_resend(
    session_id: str, question: str, customer_email: str, to: list[str]
) -> bool:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    if not api_key:
        print(
            f"[notifier] resend: RESEND_API_KEY is not set; "
            f"escalation not emailed (session {session_id})"
        )
        return False

    timestamp = _utc_timestamp()
    notify_from = os.getenv("NOTIFY_FROM", "").strip() or "onboarding@resend.dev"

    client_name = os.getenv("NOTIFY_CLIENT_NAME", "").strip()
    if not client_name:
        try:
            from src.config import load_client_config

            client_name = (
                load_client_config("vizara").get("display_name") or ""
            ).strip()
        except Exception:
            client_name = ""
    client_name = client_name or "Vizara Studio"

    snippet = " ".join(question.split())[:60]
    subject = f"New escalation: {client_name} — {snippet}"

    from html import escape

    safe_email = escape(customer_email or "")
    safe_client = escape(client_name)
    safe_session = escape(session_id)
    safe_question = escape(question).replace("\n", "<br>")
    mailto = f"mailto:{escape(customer_email or '')}"

    html_body = f"""<!DOCTYPE html>
<html>
<body style="margin:0;padding:0;background:#F1F3F1;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F1F3F1;padding:24px 0;">
    <tr>
      <td align="center">
        <table role="presentation" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:600px;background:#ffffff;border:1px solid #E3E7E3;border-radius:12px;font-family:Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;color:#1C2E1E;">
          <tr>
            <td style="padding:28px 32px 8px;">
              <p style="margin:0;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#4D6D47;font-weight:600;">Vizara Support</p>
              <h1 style="margin:8px 0 0;font-size:22px;line-height:1.3;font-weight:600;">New escalation</h1>
            </td>
          </tr>
          <tr>
            <td style="padding:16px 32px 0;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;line-height:1.6;">
                <tr>
                  <td style="padding:8px 0;color:#5A635A;width:150px;vertical-align:top;">Customer email</td>
                  <td style="padding:8px 0;color:#1C2E1E;">{safe_email}</td>
                </tr>
                <tr>
                  <td style="padding:8px 0;color:#5A635A;vertical-align:top;">Client</td>
                  <td style="padding:8px 0;color:#1C2E1E;">{safe_client}</td>
                </tr>
                <tr>
                  <td style="padding:8px 0;color:#5A635A;vertical-align:top;">Session</td>
                  <td style="padding:8px 0;color:#1C2E1E;">{safe_session}</td>
                </tr>
                <tr>
                  <td style="padding:8px 0;color:#5A635A;vertical-align:top;">Time</td>
                  <td style="padding:8px 0;color:#1C2E1E;">{timestamp}</td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 32px 0;">
              <div style="border:1px solid #E3E7E3;border-radius:10px;padding:16px 18px;background:#FAFBF9;font-size:15px;line-height:1.65;color:#1C2E1E;">{safe_question}</div>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 32px 0;">
              <a href="{mailto}" style="display:inline-block;background:#1C2E1E;color:#ffffff;text-decoration:none;font-size:14px;font-weight:500;padding:12px 22px;border-radius:999px;">Reply to the customer</a>
            </td>
          </tr>
          <tr>
            <td style="padding:28px 32px 32px;">
              <p style="margin:0;border-top:1px solid #E3E7E3;padding-top:16px;font-size:12px;color:#8A928A;">Sent by the Vizara support agent</p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    payload = {
        "from": f"Vizara Bot <{notify_from}>",
        "to": [to[0]],
        "reply_to": customer_email,
        "subject": subject,
        "text": (
            f"{question}\n\n"
            f"Session ID: {session_id}\n"
            f"Timestamp: {timestamp}"
        ),
        "html": html_body,
    }
    if len(to) > 1:
        payload["cc"] = to[1:]
    data = json.dumps(payload).encode("utf-8")
    recipients = _recipient_summary(to)

    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=data,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "Vizara-Support-Agent/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if 200 <= resp.status < 300:
                print(
                    f"[notifier] resend: escalation sent for session "
                    f"{session_id} ({recipients})"
                )
                return True
            print(
                f"[notifier] resend: escalation failed for session "
                f"{session_id} ({recipients}): status {resp.status}: "
                f"{body[:2000]}"
            )
            return False
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        print(
            f"[notifier] resend: escalation failed for session "
            f"{session_id} ({recipients}): HTTP {e.code}: {body[:2000]}"
        )
        return False
    except Exception as e:
        print(
            f"[notifier] resend: escalation failed for session "
            f"{session_id} ({recipients}): {e}"
        )
        return False


def send_escalation_email(
    session_id: str, question: str, customer_email: str, to: list[str]
) -> bool:
    from dotenv import load_dotenv

    load_dotenv()

    provider = _provider()
    recipients = [str(addr).strip() for addr in (to or []) if str(addr).strip()]
    if not recipients:
        print(
            f"[notifier] {provider}: no escalation recipient; "
            f"escalation not emailed (session {session_id})"
        )
        return False

    if not _configured(provider):
        env_name = _provider_env(provider)
        print(
            f"[notifier] {provider}: not configured — {env_name} is not set; "
            f"escalation not emailed (session {session_id})"
        )
        return False

    if provider == "resend":
        return _send_resend(session_id, question, customer_email, recipients)
    return _send_formspree(session_id, question, customer_email, recipients)
