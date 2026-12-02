from pwdlib import PasswordHash
from secrets import token_urlsafe

password_hash = PasswordHash.recommended()

sessions = {}


def hash_password(password):
    return password_hash.hash(password)


def verify_password(password, hashed_password):
    return password_hash.verify(password, hashed_password)


def create_token(user_id):
    token = token_urlsafe(32)
    sessions[token] = user_id
    return token


def get_user_id(token):
    return sessions.get(token)


def remove_token(token):
    sessions.pop(token, None)