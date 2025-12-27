"""
Simple email service for sending approval emails.
Uses SMTP - configure with environment variables.

For a free/scrappy approach, you can use:
- Gmail SMTP (with app password)
- SendGrid free tier (100 emails/day)
- Mailgun free tier
- Or just copy the email template manually!
"""
import os
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional

# Email configuration from environment
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = os.getenv("FROM_EMAIL", "")
FROM_NAME = os.getenv("FROM_NAME", "Singularity Team")

# Extension download link (update this when you publish)
EXTENSION_LINK = os.getenv("EXTENSION_LINK", "https://github.com/suraj-phanindra/singularity")


def get_email_template(first_name: str, access_token: str) -> tuple[str, str, str]:
    """
    Generate email subject, plain text, and HTML content.
    Returns (subject, plain_text, html)
    """
    subject = "You're in! Welcome to Singularity Beta"

    plain_text = f"""
Hi {first_name},

Great news! You've been approved for the Singularity beta.

Singularity is a cross-platform AI memory layer that automatically syncs your context across Claude, ChatGPT, Gemini, and Perplexity. No more copy-pasting between AI platforms!

Here's how to get started:

1. Download the extension from: {EXTENSION_LINK}
2. Follow the setup instructions in the README
3. Start chatting with any supported AI platform - Singularity will automatically capture and sync your context

Your access token: {access_token}

If you have any questions or feedback, just reply to this email.

Happy exploring!
- The Singularity Team

P.S. This is an early beta, so expect some rough edges. Your feedback helps make Singularity better!
"""

    html = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #6366f1 0%, #ec4899 100%);
            padding: 30px;
            border-radius: 12px;
            text-align: center;
            margin-bottom: 30px;
        }}
        .header h1 {{
            color: white;
            margin: 0;
            font-size: 28px;
        }}
        .content {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 12px;
            margin-bottom: 20px;
        }}
        .cta-button {{
            display: inline-block;
            background: linear-gradient(135deg, #6366f1 0%, #ec4899 100%);
            color: white;
            padding: 14px 28px;
            text-decoration: none;
            border-radius: 8px;
            font-weight: 600;
            margin: 20px 0;
        }}
        .steps {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        .step {{
            display: flex;
            align-items: flex-start;
            margin-bottom: 15px;
        }}
        .step-number {{
            background: #6366f1;
            color: white;
            width: 28px;
            height: 28px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: bold;
            margin-right: 12px;
            flex-shrink: 0;
        }}
        .token {{
            background: #e8e8e8;
            padding: 10px 15px;
            border-radius: 6px;
            font-family: monospace;
            font-size: 12px;
            word-break: break-all;
        }}
        .footer {{
            text-align: center;
            color: #666;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Welcome to Singularity!</h1>
    </div>

    <div class="content">
        <p>Hi {first_name},</p>

        <p><strong>Great news!</strong> You've been approved for the Singularity beta.</p>

        <p>Singularity is a cross-platform AI memory layer that automatically syncs your context across Claude, ChatGPT, Gemini, and Perplexity. No more copy-pasting between AI platforms!</p>

        <a href="{EXTENSION_LINK}" class="cta-button">Get Started</a>

        <div class="steps">
            <h3>How to set up:</h3>
            <div class="step">
                <div class="step-number">1</div>
                <div>Download the extension from the link above</div>
            </div>
            <div class="step">
                <div class="step-number">2</div>
                <div>Follow the setup instructions in the README</div>
            </div>
            <div class="step">
                <div class="step-number">3</div>
                <div>Start chatting with any supported AI platform - Singularity will automatically capture and sync your context</div>
            </div>
        </div>

        <p><strong>Your access token:</strong></p>
        <div class="token">{access_token}</div>

        <p>If you have any questions or feedback, just reply to this email.</p>

        <p>Happy exploring!<br>
        <strong>The Singularity Team</strong></p>
    </div>

    <div class="footer">
        <p>P.S. This is an early beta, so expect some rough edges. Your feedback helps make Singularity better!</p>
    </div>
</body>
</html>
"""

    return subject, plain_text, html


async def send_approval_email(
    to_email: str,
    first_name: str,
    access_token: str
) -> dict:
    """
    Send an approval email to the user.
    Returns success status and message.
    """
    # Check if email is configured
    if not SMTP_USER or not SMTP_PASSWORD:
        return {
            "success": False,
            "message": "Email not configured. Set SMTP_USER and SMTP_PASSWORD environment variables.",
            "template": get_email_template(first_name, access_token)
        }

    subject, plain_text, html = get_email_template(first_name, access_token)

    # Create message
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{FROM_NAME} <{FROM_EMAIL or SMTP_USER}>"
    msg["To"] = to_email

    # Attach both plain text and HTML versions
    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(html, "html"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=SMTP_HOST,
            port=SMTP_PORT,
            username=SMTP_USER,
            password=SMTP_PASSWORD,
            start_tls=True,
        )
        return {"success": True, "message": "Email sent successfully"}
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to send email: {str(e)}",
            "template": get_email_template(first_name, access_token)
        }


def get_email_template_for_copy(first_name: str, access_token: str) -> dict:
    """
    Get the email template for manual copying.
    Useful when SMTP is not configured.
    """
    subject, plain_text, _ = get_email_template(first_name, access_token)
    return {
        "subject": subject,
        "body": plain_text.strip()
    }
