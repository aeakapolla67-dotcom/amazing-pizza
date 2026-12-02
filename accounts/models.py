from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    notification_email = models.EmailField(blank=True, help_text="อีเมลสำหรับรับการแจ้งเตือน")
    email_enabled = models.BooleanField(default=True, verbose_name="แจ้งเตือนทางอีเมล")
    phone = models.CharField(max_length=20, blank=True, verbose_name="เบอร์โทรศัพท์")
    line_user_id = models.CharField(max_length=100, blank=True, verbose_name="User ID บน Line")
    line_enabled = models.BooleanField(default=False, verbose_name="แจ้งเตือนทาง Line")

    def __str__(self):
        return f"Profile: {self.user.username}"

    class Meta:
        verbose_name_plural = "Profiles"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


class EmailVerification(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="email_verification")
    email = models.EmailField()
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.email} - {'ยืนยันแล้ว' if self.is_verified else 'รอยืนยัน'}"


class Address(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="addresses"
    )
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20)
    province = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    subdistrict = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=10, blank=True)
    detail = models.TextField(blank=True, help_text="บ้านเลขที่ ถนน หมู่บ้าน etc.")
    is_default = models.BooleanField(default=False)
    lat = models.FloatField(blank=True, null=True)
    lng = models.FloatField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Addresses"
        ordering = ["-is_default", "-created_at"]

    @property
    def full_address(self):
        parts = [self.detail, self.subdistrict, self.district, self.province]
        if self.postal_code:
            parts.append(self.postal_code)
        return " ".join(p for p in parts if p)

    def save(self, *args, **kwargs):
        if self.is_default:
            Address.objects.filter(user=self.user, is_default=True).exclude(
                pk=self.pk
            ).update(is_default=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} - {self.province}"
