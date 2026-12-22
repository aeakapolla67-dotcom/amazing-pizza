from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from products.thai_address import THAI_PROVINCES
from products.thai_subdistricts import THAI_SUBDISTRICTS
from .disposable_email_domains import is_disposable_email
from .models import Address, Profile


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label="อีเมล",
        widget=forms.EmailInput(attrs={"class": "form-control form-control-lg", "placeholder": "example@email.com"})
    )

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control form-control-lg"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs["class"] = "form-control form-control-lg"
        self.fields["password2"].widget.attrs["class"] = "form-control form-control-lg"

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("อีเมลนี้ถูกใช้งานแล้ว")
        if is_disposable_email(email):
            raise forms.ValidationError("ไม่รองรับอีเมลชั่วคราว กรุณาใช้อีเมลจริงของคุณ")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["notification_email", "email_enabled", "phone"]
        labels = {
            "notification_email": "อีเมลรับการแจ้งเตือน",
            "email_enabled": "แจ้งเตือนทางอีเมล",
            "phone": "เบอร์โทรศัพท์",
        }
        widgets = {
            "notification_email": forms.EmailInput(attrs={"class": "form-control-custom w-100", "placeholder": "example@email.com"}),
            "phone": forms.TextInput(attrs={"class": "form-control-custom w-100", "placeholder": "081-234-5678", "inputmode": "tel"}),
        }


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = [
            "name", "phone", "province", "district",
            "subdistrict", "postal_code", "detail", "is_default",
            "lat", "lng",
        ]
        widgets = {
            "detail": forms.Textarea(attrs={"rows": 2, "placeholder": "บ้านเลขที่ ถนน หมู่บ้าน"}),
            "province": forms.Select(attrs={"class": "form-select", "id": "provinceSelect"}),
            "district": forms.Select(attrs={"class": "form-select", "id": "districtSelect"}),
            "subdistrict": forms.Select(attrs={"class": "form-select", "id": "subdistrictSelect"}),
            "postal_code": forms.TextInput(attrs={"class": "form-control", "placeholder": "รหัสไปรษณีย์"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "inputmode": "numeric", "placeholder": "08xxxxxxxx"}),
        }

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        if not phone.isdigit() or not (9 <= len(phone) <= 10):
            raise forms.ValidationError("เบอร์โทรศัพท์ต้องเป็นตัวเลขเท่านั้น 9-10 หลัก")
        return phone

    def clean_postal_code(self):
        postal_code = self.cleaned_data.get("postal_code", "").strip()
        if postal_code and (not postal_code.isdigit() or len(postal_code) != 5):
            raise forms.ValidationError("รหัสไปรษณีย์ต้องเป็นตัวเลข 5 หลัก")
        return postal_code

    def clean(self):
        # ตรวจว่าตำบล/อำเภอ/จังหวัดที่ส่งมาสัมพันธ์กันจริง โดยเทียบกับข้อมูลของระบบเราเอง
        # (products/thai_address.py, products/thai_subdistricts.py) ไม่ใช่แค่เชื่อค่าที่ผู้ใช้พิมพ์มา
        cleaned = super().clean()
        province = (cleaned.get("province") or "").strip()
        district = (cleaned.get("district") or "").strip()
        subdistrict = (cleaned.get("subdistrict") or "").strip()
        detail = (cleaned.get("detail") or "").strip()

        if not province:
            self.add_error("province", "กรุณาเลือกจังหวัด")
        elif province not in THAI_PROVINCES:
            self.add_error("province", "จังหวัดไม่ถูกต้อง")
        elif not district:
            self.add_error("district", "กรุณาเลือกอำเภอ/เขต")
        elif district not in THAI_PROVINCES.get(province, []):
            self.add_error("district", "อำเภอ/เขตไม่ตรงกับจังหวัดที่เลือก")
        elif not subdistrict:
            self.add_error("subdistrict", "กรุณาเลือกตำบล/แขวง")
        else:
            valid_names = [name for name, _zip in THAI_SUBDISTRICTS.get(province, {}).get(district, [])]
            if subdistrict not in valid_names:
                self.add_error("subdistrict", "ตำบล/แขวงไม่ตรงกับอำเภอที่เลือก")
        if not detail:
            self.add_error("detail", "กรุณากรอกบ้านเลขที่/ถนน/หมู่บ้าน")
        return cleaned
