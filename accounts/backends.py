from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrUsernameModelBackend(ModelBackend):
    """Authenticate with either the username or the email address.

    Login form still posts a single field named "username" (Django's
    AuthenticationForm default) — we just also try matching it against
    the user's email before giving up.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if username is None or password is None:
            return None

        UserModel = get_user_model()
        try:
            user = UserModel.objects.get(username__iexact=username)
        except UserModel.DoesNotExist:
            # Fall back to email lookup. Emails aren't guaranteed unique at
            # the DB level (see RegisterForm.clean_email for the new-account
            # guard), so if more than one account shares an email we refuse
            # to guess which one — same behavior as "user not found".
            candidates = list(UserModel.objects.filter(email__iexact=username))
            if len(candidates) != 1:
                return None
            user = candidates[0]

        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
