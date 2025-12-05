from fastapi import Response
from starlette.status import HTTP_200_OK, HTTP_400_BAD_REQUEST, HTTP_403_FORBIDDEN, HTTP_500_INTERNAL_SERVER_ERROR

def success(res: Response, message: str = "", body: dict = None):
    """
    Return a successful API response
    """
    if body is None:
        body = {}
    res.status_code = HTTP_200_OK
    return {"success": True, "code": res.status_code, "message": message, "body": body}

def error400(res: Response, message: str = "Bad Request", body: dict = None):
    if body is None:
        body = {}
    res.status_code = HTTP_400_BAD_REQUEST
    return {"success": False, "code": res.status_code, "message": message, "body": body}

def error403(res: Response, message: str = "Forbidden", body: dict = None):
    if body is None:
        body = {}
    res.status_code = HTTP_403_FORBIDDEN
    return {"success": False, "code": res.status_code, "message": message, "body": body}

def error500(res: Response, message: str = "Something went wrong", body: dict = None):
    if body is None:
        body = {}
    res.status_code = HTTP_500_INTERNAL_SERVER_ERROR
    return {"success": False, "code": res.status_code, "message": message, "body": body}
