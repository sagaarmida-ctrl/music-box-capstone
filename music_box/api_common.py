from flask import Blueprint, jsonify


# Shared Blueprint
bp = Blueprint("main", __name__)


# Shared error response helper
def _error(code, message, status):
    return jsonify(code=code, message=message), status