CURRENT_USER_ID = 1  # TEMPORAL: se reemplaza por el usuario del token en el login


def get_current_user_id() -> int:
    return CURRENT_USER_ID