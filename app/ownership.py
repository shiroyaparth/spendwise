from flask import abort

from app.extensions import db


def get_owned_or_404(model, object_id: int, user_id: int):
    """
    Record sirf tab milta hai jab wo isi user ka ho.
    Doosre user ka record bhi 404 deta hai (403 nahi), taaki id ke exist karne ka pata na chale.
    """
    obj = db.session.get(model, object_id)
    if obj is None or obj.user_id != user_id:
        abort(404)
    return obj