import uuid

from .models import Cart


def get_cart(request):
    session = getattr(request, "session", None)

    if session is None:
        return None

    if hasattr(session, "session_key"):
        session_id = session.session_key

        if not session_id:
            session.create()
            session_id = session.session_key
    else:
        session_id = session.get("session_id")

        if not session_id:
            session_id = uuid.uuid4().hex
            session["session_id"] = session_id

    cart, created = Cart.objects.get_or_create(session_id=session_id)
    return cart