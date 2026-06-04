from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags


def send_html_email(
    *,
    subject: str,
    template: str,
    context: dict,
    recipient: str | list[str],
    fail_silently: bool = False,
):
    """
    Render an HTML email template and send it (with a plain-text fallback).

    Args:
        subject: email subject line
        template: template path, e.g. "emails/otp_login.html"
        context: dict passed to the template
        recipient: a single email or list of emails
        fail_silently: passed to Django's send()
    """
    # Inject defaults so child templates always have these available
    base_context = {
        "site_name": "AMS - NIELIT Agartala",
        "site": "https://ams.nielitagt.in",
        "support_email": "ams@nielitagt.in",
    }
    base_context.update(context)

    html_body = render_to_string(template, base_context)
    text_body = strip_tags(html_body)

    to_list = [recipient] if isinstance(recipient, str) else recipient

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=to_list,
    )
    msg.attach_alternative(html_body, "text/html")
    msg.send(fail_silently=fail_silently)


def send_custom_email(subject, body, recipients, attachments=None, cc=None, template="emails/custom_message.html"):
    """Send a custom HTML email (wrapped in base_email.html) to one or many recipients."""
    if isinstance(recipients, str):
        recipients = [recipients]
    recipients = [r for r in recipients if r]
    if not recipients:
        return 0

    context = {
        "subject": subject,
        "body": body,
        "site_name": getattr(settings, "SITE_NAME", "NIELIT Agartala"),
        "site": getattr(settings, "SITE_URL", ""),
    }
    html_content = render_to_string(template, context)
    text_content = strip_tags(body)
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None)

    if len(recipients) == 1:
        msg = EmailMultiAlternatives(subject, text_content, from_email, to=recipients)
    else:
        if isinstance(cc, str):
            cc = [cc]
        cc = [c for c in (cc or []) if c and c not in recipients]
        msg = EmailMultiAlternatives(subject, text_content, from_email, bcc=recipients, cc=cc)

    msg.attach_alternative(html_content, "text/html")

    for f in (attachments or []):
        msg.attach(f.name, f.read(), f.content_type or "application/pdf")
    
    return msg.send()