import logging
import secrets

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash, views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from django.contrib.auth.forms import SetPasswordForm

from products.rate_limit import rate_limit, is_rate_limited
from products.thai_address import THAI_PROVINCES, PROVINCE_CHOICES
from .forms import AddressForm, RegisterForm, ProfileForm
from .models import Address, EmailVerification, Profile

logger = logging.getLogger(__name__)


def generate_verification_code():
    # secrets, not random — this feeds one-time verification codes, so it
    # needs a CSPRNG rather than the predictable Mersenne Twister.
    return str(secrets.randbelow(900000) + 100000)


def send_verification_email(user, email, code):
    """Send the verification code email. Returns True on success, False
    otherwise, so callers can tell the user honestly instead of always
    claiming "ส่งสำเร็จ" regardless of what actually happened."""
    subject = f"ยืนยันอีเมลของคุณ - {settings.SHOP_NAME}"
    message = f"""สวัสดี {user.username},

รหัสยืนยันอีเมลของคุณคือ: {code}

กรุณากรอกรหัสนี้ในหน้าเว็บเพื่อยืนยันอีเมลของคุณ

ขอบคุณที่ใช้บริการ {settings.SHOP_NAME}
"""
    try:
        sent_count = send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False)
        return sent_count > 0
    except Exception:
        logger.warning("Failed to send verification email to %s", email)
        return False


@method_decorator(rate_limit("login", max_requests=10, window=60), name="dispatch")
class RateLimitedLoginView(auth_views.LoginView):
    template_name = "accounts/login.html"


@rate_limit("register", max_requests=3, window=300)
def register(request):
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()
            profile = user.profile
            profile.notification_email = user.email
            profile.save()

            email_code = generate_verification_code()
            EmailVerification.objects.create(user=user, email=user.email, code=email_code)
            if send_verification_email(user, user.email, email_code):
                messages.success(request, "เราได้ส่งรหัสยืนยันไปยังอีเมลของคุณแล้ว")
            else:
                messages.error(request, "ส่งอีเมลยืนยันไม่สำเร็จ กรุณาตรวจสอบว่าอีเมลถูกต้อง แล้วกดขอรหัสใหม่อีกครั้ง")
            return redirect("verify", user_id=user.pk)
    else:
        form = RegisterForm()
    return render(request, "accounts/register.html", {"form": form})


@rate_limit("verify", max_requests=10, window=300)
def verify(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if user.is_active:
        messages.info(request, "บัญชีนี้ได้รับการยืนยันแล้ว")
        return redirect("login")

    email_ver = EmailVerification.objects.filter(user=user).first()

    if request.method == "POST":
        action = request.POST.get("action", "")
        code = request.POST.get("code", "").strip()

        if action == "verify_email" and email_ver:
            if code == email_ver.code and not email_ver.is_verified:
                email_ver.is_verified = True
                email_ver.save()
                user.is_active = True
                user.save()
                messages.success(request, "ยืนยันอีเมลสำเร็จ! สามารถเข้าสู่ระบบได้เลย")
                return redirect("login")
            messages.error(request, "รหัสยืนยันอีเมลไม่ถูกต้อง")

        else:
            messages.error(request, "กรุณากรอกรหัสให้ถูกต้อง")

    return render(request, "accounts/verify.html", {
        "email_ver": email_ver,
        "user_id": user.pk,
        "debug": settings.DEBUG,
    })


@rate_limit("resend_email_code", max_requests=3, window=300)
def resend_email_code(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if user.is_active:
        messages.info(request, "บัญชีนี้ยืนยันแล้ว")
        return redirect("login")

    verification, created = EmailVerification.objects.get_or_create(
        user=user,
        defaults={"email": user.email, "code": generate_verification_code()},
    )
    if not created:
        verification.code = generate_verification_code()
        verification.save()

    if send_verification_email(user, user.email, verification.code):
        messages.success(request, "ส่งรหัสยืนยันใหม่ไปยังอีเมลของคุณแล้ว")
    else:
        messages.error(request, "ส่งอีเมลยืนยันไม่สำเร็จ กรุณาลองใหม่อีกครั้ง หรือติดต่อร้าน")
    return redirect("verify", user_id=user.pk)


# ---------- Password Reset with Code Verification ----------

@rate_limit("password_reset_request", max_requests=3, window=300)
def password_reset_request(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        user = User.objects.filter(email=email, is_active=True).order_by("pk").first()

        # Always take the same path whether or not the email is registered,
        # and always show the same message — otherwise this form lets anyone
        # check which emails have an account here (user enumeration).
        code = generate_verification_code()
        request.session["reset_user_id"] = user.pk if user else -1
        request.session["reset_code"] = code
        request.session["reset_email"] = email
        request.session.pop("reset_verified", None)

        if user is not None:
            send_verification_email(user, user.email, code)

        messages.success(request, "ถ้าอีเมลนี้มีอยู่ในระบบ เราได้ส่งรหัสยืนยันไปให้แล้ว กรุณาตรวจสอบอีเมล")
        return redirect("password_reset_verify")

    return render(request, "accounts/password_reset_request.html")


@rate_limit("password_reset_verify", max_requests=10, window=300)
def password_reset_verify(request):
    user_id = request.session.get("reset_user_id")
    correct_code = request.session.get("reset_code")
    email = request.session.get("reset_email")

    if not all([user_id, correct_code, email]):
        messages.error(request, "กรุณาเริ่มต้นกระบวนการรีเซ็ตรหัสผ่านใหม่")
        return redirect("password_reset_request")

    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        if code == correct_code:
            request.session["reset_verified"] = True
            return redirect("password_reset_change")
        messages.error(request, "รหัสยืนยันไม่ถูกต้อง")

    return render(request, "accounts/password_reset_verify.html", {
        "email": email,
        "debug_code": correct_code if settings.DEBUG else None,
    })


@rate_limit("password_reset_change", max_requests=5, window=300)
def password_reset_change(request):
    user_id = request.session.get("reset_user_id")
    # Require the code step to have actually succeeded — user_id alone gets
    # set as soon as password_reset_request is submitted, before any code is
    # checked, so without this flag anyone who knows the target's email could
    # skip straight here and set a new password without the code at all.
    if not user_id or not request.session.get("reset_verified"):
        messages.error(request, "กรุณาเริ่มต้นกระบวนการรีเซ็ตรหัสผ่านใหม่")
        return redirect("password_reset_request")

    user = get_object_or_404(User, pk=user_id)

    if request.method == "POST":
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            request.session.pop("reset_user_id", None)
            request.session.pop("reset_code", None)
            request.session.pop("reset_email", None)
            request.session.pop("reset_verified", None)
            messages.success(request, "เปลี่ยนรหัสผ่านสำเร็จ! กรุณาเข้าสู่ระบบด้วยรหัสผ่านใหม่")
            return redirect("login")
    else:
        form = SetPasswordForm(user)

    return render(request, "accounts/password_reset_change.html", {"form": form})


# ---------- Password Change (Logged-in, with Email Code) ----------

@login_required
@rate_limit("password_change_request", max_requests=3, window=300)
def password_change_request(request):
    """Send the code the moment this page is reached — no separate "click
    to send" step, since (unlike the logged-out password_reset flow) we
    already know which email to use. Also doubles as the "ส่งอีกครั้ง"
    resend link from password_change_verify."""
    code = generate_verification_code()
    request.session["change_user_id"] = request.user.pk
    request.session["change_code"] = code
    request.session["change_email"] = request.user.email
    request.session.pop("change_verified", None)
    if send_verification_email(request.user, request.user.email, code):
        messages.success(request, "ส่งรหัสยืนยันไปยังอีเมลของคุณแล้ว")
    else:
        messages.error(request, "ส่งอีเมลไม่สำเร็จ กรุณาลองใหม่อีกครั้ง")
    return redirect("password_change_verify")


@login_required
@rate_limit("password_change_verify", max_requests=10, window=300)
def password_change_verify(request):
    user_id = request.session.get("change_user_id")
    correct_code = request.session.get("change_code")
    email = request.session.get("change_email")

    if not all([user_id, correct_code, email]):
        messages.error(request, "กรุณาเริ่มต้นกระบวนการเปลี่ยนรหัสผ่านใหม่")
        return redirect("password_change_request")

    if request.user.pk != user_id:
        messages.error(request, "กรุณาเริ่มต้นกระบวนการเปลี่ยนรหัสผ่านใหม่")
        return redirect("password_change_request")

    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        if code == correct_code:
            request.session["change_verified"] = True
            return redirect("password_change_confirm")
        messages.error(request, "รหัสยืนยันไม่ถูกต้อง")

    return render(request, "accounts/password_change_verify.html", {
        "email": email,
        "debug_code": correct_code if settings.DEBUG else None,
    })


@login_required
@rate_limit("password_change_confirm", max_requests=5, window=300)
def password_change_confirm(request):
    user_id = request.session.get("change_user_id")
    # Same fix as password_reset_change: require the code step to have
    # actually succeeded, not just that change_user_id was set (it's set the
    # moment password_change_request runs, before any code is checked).
    if not user_id or not request.session.get("change_verified"):
        messages.error(request, "กรุณาเริ่มต้นกระบวนการเปลี่ยนรหัสผ่านใหม่")
        return redirect("password_change_request")

    if request.user.pk != user_id:
        messages.error(request, "กรุณาเริ่มต้นกระบวนการเปลี่ยนรหัสผ่านใหม่")
        return redirect("password_change_request")

    user = request.user

    if request.method == "POST":
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            # Without this, changing the password invalidates the current
            # session's auth hash and silently logs the user out — they'd
            # never actually see the "changed successfully" page.
            update_session_auth_hash(request, user)
            request.session.pop("change_user_id", None)
            request.session.pop("change_code", None)
            request.session.pop("change_email", None)
            request.session.pop("change_verified", None)
            messages.success(request, "เปลี่ยนรหัสผ่านสำเร็จ!")
            return redirect("notification_settings")
    else:
        form = SetPasswordForm(user)

    return render(request, "accounts/password_change_confirm.html", {"form": form})


@login_required
def address_list(request):
    addresses = Address.objects.filter(user=request.user)
    return render(request, "accounts/address_list.html", {"addresses": addresses})


@login_required
def address_create(request):
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            addr = form.save(commit=False)
            addr.user = request.user
            addr.save()
            messages.success(request, "เพิ่มที่อยู่จัดส่งเรียบร้อยแล้ว")
            return redirect("address_list")
    else:
        form = AddressForm()
    return render(request, "accounts/address_form.html", {
        "form": form,
        "title": "เพิ่มที่อยู่",
        "provinces": PROVINCE_CHOICES,
        "all_districts": THAI_PROVINCES,
    })


@login_required
def address_edit(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    next_url = request.GET.get("next") or request.POST.get("next") or "address_list"
    # กัน open redirect: อนุญาตเฉพาะ path/โดเมนของเว็บเราเอง
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = "address_list"
    if request.method == "POST":
        form = AddressForm(request.POST, instance=addr)
        if form.is_valid():
            form.save()
            messages.success(request, "บันทึกที่อยู่จัดส่งเรียบร้อยแล้ว")
            return redirect(next_url)
    else:
        form = AddressForm(instance=addr)
    return render(request, "accounts/address_form.html", {
        "form": form,
        "title": "แก้ไขที่อยู่",
        "provinces": PROVINCE_CHOICES,
        "all_districts": THAI_PROVINCES,
        "next": next_url,
    })


@login_required
@require_POST
def address_delete(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    addr.delete()
    messages.success(request, "ลบที่อยู่แล้ว")
    return redirect("address_list")


@login_required
@require_POST
def address_set_default(request, pk):
    addr = get_object_or_404(Address, pk=pk, user=request.user)
    Address.objects.filter(user=request.user, is_default=True).update(is_default=False)
    addr.is_default = True
    addr.save()
    messages.success(request, "ตั้งเป็นที่อยู่เริ่มต้นแล้ว")
    return redirect("address_list")


@login_required
def notification_settings(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    action = request.POST.get("action", "")

    # Handle verify actions
    if action == "send_email_code":
        if is_rate_limited(
            "notification_email_code", request.user.pk, max_requests=3, window=300
        ):
            messages.error(request, "ขอรหัสยืนยันบ่อยเกินไป กรุณารอสักครู่แล้วลองใหม่")
            return redirect("notification_settings")
        new_email = request.POST.get("notification_email", "").strip()
        if new_email:
            profile.notification_email = new_email
            profile.save(update_fields=["notification_email"])
        code = generate_verification_code()
        EmailVerification.objects.update_or_create(
            user=request.user,
            defaults={"email": profile.notification_email, "code": code, "is_verified": False},
        )
        if send_verification_email(request.user, profile.notification_email, code):
            messages.success(request, "ส่งรหัสยืนยันไปยังอีเมลแล้ว")
        else:
            messages.error(request, "ส่งอีเมลไม่สำเร็จ กรุณาตรวจสอบอีเมลแล้วลองใหม่")
        return redirect("notification_settings")

    if action == "confirm_email_code":
        code = request.POST.get("code", "").strip()
        try:
            ev = EmailVerification.objects.get(user=request.user)
            if code == ev.code and not ev.is_verified:
                ev.is_verified = True
                ev.save()
                messages.success(request, "ยืนยันอีเมลสำเร็จ")
            else:
                messages.error(request, "รหัสยืนยันอีเมลไม่ถูกต้อง")
        except EmailVerification.DoesNotExist:
            messages.error(request, "กรุณาขอรหัสยืนยันก่อน")
        return redirect("notification_settings")

    # Handle profile form save
    if action == "save_profile":
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            old_email = Profile.objects.get(user=request.user).notification_email
            form.save()
            new_email = profile.notification_email
            if old_email != new_email:
                EmailVerification.objects.filter(user=request.user).update(is_verified=False)
            messages.success(request, "บันทึกการตั้งค่าแล้ว ✅")
            return redirect("notification_settings")
    else:
        form = ProfileForm(instance=profile)

    # Get verification status
    email_ver = EmailVerification.objects.filter(user=request.user).first()

    return render(request, "accounts/notification_settings.html", {
        "form": form,
        "email_ver": email_ver,
        "debug": settings.DEBUG,
    })


def get_districts_api(request):
    province = request.GET.get("province", "")
    districts = THAI_PROVINCES.get(province, [])
    return JsonResponse({"districts": districts})
