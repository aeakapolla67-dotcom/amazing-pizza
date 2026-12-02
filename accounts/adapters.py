from allauth.account.adapter import DefaultAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.contrib.auth.models import User
from django.shortcuts import redirect


class VerifyRedirectAccountAdapter(DefaultAccountAdapter):
    """Without this, a Google login attempt on an account that's still
    unverified (is_active=False — see AutoConnectSocialAccountAdapter.
    save_user below) hits allauth's own generic "account_inactive" page,
    a dead end with no way back to entering the code. Send them to our
    verify page instead — the same one shown right after signup."""

    def respond_user_inactive(self, request, user):
        """Send a fresh code here too — not just on first signup. Without
        this, a retry login on an account whose original code was never
        actually delivered (e.g. the SMTP credentials were broken at
        signup time) dead-ends: the user only sees a stale code they never
        received, with no obvious way to trigger a new send."""
        if user.email:
            from .models import EmailVerification
            from .views import generate_verification_code, send_verification_email

            code = generate_verification_code()
            EmailVerification.objects.update_or_create(
                user=user,
                defaults={"email": user.email, "code": code, "is_verified": False},
            )
            send_verification_email(user, user.email, code)
        messages.info(request, "เราได้ส่งรหัสยืนยันไปยังอีเมลของคุณแล้ว กรุณายืนยันก่อนเข้าใช้งาน")
        return redirect("verify", user_id=user.pk)


class AutoConnectSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Without this, logging in with Google using an email that already
    belongs to a manually-registered account creates a SECOND, separate
    User (allauth doesn't auto-link by email out of the box) — the
    customer ends up with two accounts and two separate order histories.

    Google verifies the email itself, so it's safe to trust it here and
    connect the social login to the existing account instead."""

    def pre_social_login(self, request, sociallogin):
        if sociallogin.is_existing:
            return

        email = sociallogin.user.email
        if not email:
            return

        try:
            existing_user = User.objects.get(email__iexact=email)
        except (User.DoesNotExist, User.MultipleObjectsReturned):
            # No match, or an ambiguous pre-existing duplicate (legacy data
            # from before RegisterForm enforced unique emails) — don't
            # guess, fall back to allauth's normal new-account flow.
            return

        sociallogin.connect(request, existing_user)

    def save_user(self, request, sociallogin, form=None):
        """Brand-new signup via Google (pre_social_login found no existing
        account to connect to instead). Without this, the profile's
        notification_email stays blank for these users — the manual
        registration flow (accounts.views.register) copies it over, but
        that view is never hit on this path.

        Google already verifies the address, but we still run our own
        code-based verification before trusting it for order/payment
        notifications — same guarantee every other email on this site
        gets, and it catches the rare case where Google's claimed address
        isn't actually a reachable inbox.

        It also gates login the same way the manual register() view does:
        without this, a brand-new Google signup would land the user in an
        already-logged-in session immediately, skipping the email-verify
        step entirely (ACCOUNT_EMAIL_VERIFICATION is "none" — allauth's own
        signup/login forms aren't used, so nothing else enforces this)."""
        user = super().save_user(request, sociallogin, form)

        from .models import EmailVerification, Profile
        from .views import generate_verification_code, send_verification_email

        profile, _ = Profile.objects.get_or_create(user=user)
        profile.notification_email = user.email
        profile.save(update_fields=["notification_email"])

        if user.email:
            code = generate_verification_code()
            EmailVerification.objects.update_or_create(
                user=user,
                defaults={"email": user.email, "code": code, "is_verified": False},
            )
            send_verification_email(user, user.email, code)

        # Same activation gate as manual register(): keep the account
        # inactive until the code is confirmed, and send the user straight
        # to our own verify page instead of letting allauth log them in
        # (or fall back to its generic "account inactive" page).
        user.is_active = False
        user.save(update_fields=["is_active"])
        messages.info(request, "เราได้ส่งรหัสยืนยันไปยังอีเมลของคุณแล้ว กรุณายืนยันก่อนเข้าใช้งาน")
        raise ImmediateHttpResponse(redirect("verify", user_id=user.pk))
