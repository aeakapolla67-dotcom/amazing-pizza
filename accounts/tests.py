"""
Regression tests for the accounts fixes made during the code-review pass:
- Login with either username or email (EmailOrUsernameModelBackend).
- Disposable-email and duplicate-email rejection at registration.
- password_reset_request must not crash when multiple accounts share an
  email (a pre-existing data state the new validation can't retroactively
  clean up).
- password_reset_change / password_change_confirm must not be reachable
  without actually verifying the emailed code first.
- password_reset_request must respond identically for a known vs. unknown
  email (no user enumeration).
"""
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import RequestFactory, TestCase
from django.urls import reverse

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount, SocialLogin

from .adapters import AutoConnectSocialAccountAdapter
from .forms import RegisterForm
from .models import Address


class EmailOrUsernameBackendTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="pizzafan", email="pizzafan@example.com", password="TestPass123!"
        )

    def test_login_with_username(self):
        self.assertIsNotNone(authenticate(username="pizzafan", password="TestPass123!"))

    def test_login_with_email(self):
        self.assertIsNotNone(authenticate(username="pizzafan@example.com", password="TestPass123!"))

    def test_login_with_email_case_insensitive(self):
        self.assertIsNotNone(authenticate(username="PizzaFan@Example.com", password="TestPass123!"))

    def test_wrong_password_rejected(self):
        self.assertIsNone(authenticate(username="pizzafan", password="wrong"))

    def test_unknown_identifier_rejected(self):
        self.assertIsNone(authenticate(username="no_such_user", password="whatever"))

    def test_ambiguous_email_is_refused_not_guessed(self):
        # Two accounts sharing an email (pre-existing data, since new
        # registrations now block this) — must not guess which one to log in.
        User.objects.create_user(username="other", email="pizzafan@example.com", password="TestPass123!")
        self.assertIsNone(authenticate(username="pizzafan@example.com", password="TestPass123!"))


class RegisterFormValidationTests(TestCase):
    def _form_data(self, email):
        return {
            "username": "newcustomer",
            "email": email,
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        }

    def test_disposable_email_rejected(self):
        form = RegisterForm(self._form_data("someone@mailinator.com"))
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_duplicate_email_rejected(self):
        User.objects.create_user(username="existing", email="taken@example.com", password="x")
        form = RegisterForm(self._form_data("taken@example.com"))
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_normal_email_accepted(self):
        form = RegisterForm(self._form_data("fresh_customer@example.com"))
        self.assertTrue(form.is_valid(), form.errors)


class GoogleLoginAutoConnectTests(TestCase):
    """Without AutoConnectSocialAccountAdapter, a Google login using an
    email that already belongs to a manually-registered account creates a
    SECOND, separate User instead of logging into the existing one."""

    def _build_sociallogin(self, email):
        factory = RequestFactory()
        request = factory.get("/accounts/google/login/callback/")
        request.session = self.client.session
        social_account = SocialAccount(provider="google", uid="google-uid-test")
        google_user = User(username="google_generated_username", email=email)
        sociallogin = SocialLogin(user=google_user, account=social_account, email_addresses=[])
        sociallogin.email_addresses = [EmailAddress(email=email, verified=True, primary=True)]
        return request, sociallogin

    def test_connects_to_existing_account_with_same_email(self):
        existing = User.objects.create_user(
            username="manual_signup", email="same@example.com", password="x", is_active=True
        )
        request, sociallogin = self._build_sociallogin("same@example.com")

        AutoConnectSocialAccountAdapter().pre_social_login(request, sociallogin)

        self.assertTrue(sociallogin.is_existing)
        self.assertEqual(sociallogin.user.pk, existing.pk)

    def test_no_match_falls_back_to_normal_signup(self):
        request, sociallogin = self._build_sociallogin("nobody_yet@example.com")

        AutoConnectSocialAccountAdapter().pre_social_login(request, sociallogin)

        self.assertFalse(sociallogin.is_existing)

    def test_ambiguous_duplicate_emails_do_not_guess(self):
        User.objects.create_user(username="dup_a", email="dup@example.com", password="x")
        User.objects.create_user(username="dup_b", email="dup@example.com", password="x")
        request, sociallogin = self._build_sociallogin("dup@example.com")

        AutoConnectSocialAccountAdapter().pre_social_login(request, sociallogin)

        self.assertFalse(sociallogin.is_existing)


class PasswordResetDuplicateEmailTests(TestCase):
    def test_does_not_crash_when_email_is_shared(self):
        User.objects.create_user(username="dup1", email="shared@example.com", password="x", is_active=True)
        User.objects.create_user(username="dup2", email="shared@example.com", password="x", is_active=True)

        response = self.client.post(reverse("password_reset_request"), {"email": "shared@example.com"})

        # Must redirect to the verify step, not crash with a 500.
        self.assertEqual(response.status_code, 302)


class PasswordResetVerificationBypassTests(TestCase):
    """password_reset_change used to only check that reset_user_id was set —
    but that happens at the *request* step, before any code is checked. So
    anyone who knew a victim's email could call password_reset_request,
    then skip straight to password_reset_change and set a new password
    without ever seeing the emailed code. Fixed by gating on a
    reset_verified flag that's only set once the code actually matches."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="victim", email="victim@example.com", password="old-pass-123", is_active=True
        )

    def test_cannot_skip_the_code_step(self):
        self.client.post(reverse("password_reset_request"), {"email": "victim@example.com"})

        response = self.client.post(reverse("password_reset_change"), {
            "new_password1": "hacked-pass-456",
            "new_password2": "hacked-pass-456",
        })

        self.assertRedirects(response, reverse("password_reset_request"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-pass-123"))

    def test_wrong_code_does_not_unlock_the_change_step(self):
        self.client.post(reverse("password_reset_request"), {"email": "victim@example.com"})
        self.client.post(reverse("password_reset_verify"), {"code": "000000"})

        response = self.client.post(reverse("password_reset_change"), {
            "new_password1": "hacked-pass-456",
            "new_password2": "hacked-pass-456",
        })

        self.assertRedirects(response, reverse("password_reset_request"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-pass-123"))

    def test_correct_code_does_unlock_the_change_step(self):
        self.client.post(reverse("password_reset_request"), {"email": "victim@example.com"})
        code = self.client.session["reset_code"]

        verify_resp = self.client.post(reverse("password_reset_verify"), {"code": code})
        self.assertRedirects(verify_resp, reverse("password_reset_change"))

        change_resp = self.client.post(reverse("password_reset_change"), {
            "new_password1": "hacked-pass-456",
            "new_password2": "hacked-pass-456",
        })
        self.assertRedirects(change_resp, reverse("login"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("hacked-pass-456"))


class PasswordChangeVerificationBypassTests(TestCase):
    """Same bug, same fix, on the logged-in password_change_* flow."""

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="owner", email="owner@example.com", password="old-pass-123", is_active=True
        )
        self.client.force_login(self.user)

    def test_cannot_skip_the_code_step(self):
        self.client.post(reverse("password_change_request"))

        response = self.client.post(reverse("password_change_confirm"), {
            "new_password1": "hacked-pass-456",
            "new_password2": "hacked-pass-456",
        })

        # password_change_request itself always redirects on to the verify
        # step (it sends a fresh code on any request), so just check the
        # first hop rather than assertRedirects' default 200-at-target.
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("password_change_request"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("old-pass-123"))

    def test_correct_code_does_unlock_the_confirm_step(self):
        self.client.post(reverse("password_change_request"))
        code = self.client.session["change_code"]

        verify_resp = self.client.post(reverse("password_change_verify"), {"code": code})
        self.assertRedirects(verify_resp, reverse("password_change_confirm"))

        confirm_resp = self.client.post(reverse("password_change_confirm"), {
            "new_password1": "hacked-pass-456",
            "new_password2": "hacked-pass-456",
        })
        self.assertRedirects(confirm_resp, reverse("notification_settings"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("hacked-pass-456"))


class PasswordResetNoEnumerationTests(TestCase):
    """password_reset_request used to answer "ไม่พบอีเมลนี้ในระบบ" for an
    unregistered email — letting anyone probe which emails have an account.
    It must now behave identically either way."""

    def setUp(self):
        cache.clear()
        User.objects.create_user(
            username="known", email="known@example.com", password="x", is_active=True
        )

    def test_same_redirect_and_message_for_known_and_unknown_email(self):
        known = self.client.post(
            reverse("password_reset_request"), {"email": "known@example.com"}, follow=True
        )
        self.client.session.flush()
        unknown = self.client.post(
            reverse("password_reset_request"), {"email": "nobody@example.com"}, follow=True
        )

        self.assertEqual(known.redirect_chain, unknown.redirect_chain)
        self.assertContains(known, "ถ้าอีเมลนี้มีอยู่ในระบบ")
        self.assertContains(unknown, "ถ้าอีเมลนี้มีอยู่ในระบบ")


class AddressCSRFAndRedirectTests(TestCase):
    """ที่อยู่ต้องลบ/ตั้งค่าเริ่มต้นด้วย POST เท่านั้น และ next ต้องไม่ชี้ไปเว็บอื่น"""

    def setUp(self):
        self.user = User.objects.create_user(
            username="addr-user", email="addr@example.com", password="x"
        )
        self.client.force_login(self.user)
        self.addr = Address.objects.create(
            user=self.user,
            name="ลูกค้าทดสอบ",
            phone="0812345678",
            province="อุบลราชธานี",
            detail="123 ถนนทดสอบ",
        )

    def test_delete_requires_post(self):
        response = self.client.get(reverse("address_delete", args=[self.addr.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Address.objects.filter(pk=self.addr.pk).exists())

    def test_set_default_requires_post(self):
        response = self.client.get(reverse("address_set_default", args=[self.addr.pk]))
        self.assertEqual(response.status_code, 405)
        self.addr.refresh_from_db()
        self.assertFalse(self.addr.is_default)

    def test_edit_blocks_external_next(self):
        response = self.client.get(
            reverse("address_edit", args=[self.addr.pk]),
            {"next": "https://evil.example/phish"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["next"], "address_list")

    def test_edit_keeps_internal_next(self):
        response = self.client.get(
            reverse("address_edit", args=[self.addr.pk]), {"next": "/checkout/"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["next"], "/checkout/")
