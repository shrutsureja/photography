from fastapi import APIRouter, Request, Response

from photo_api.features.auth.schemas import LoginRequest, User
from photo_api.features.auth.service import SESSION_LIFETIME
from photo_api.http.cookies import STUDIO_COOKIE, set_cookie
from photo_api.http.deps import ContainerDep, CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginRequest, response: Response, container: ContainerDep) -> User:
    result = container.auth.login(body.email, body.password)
    set_cookie(
        response, STUDIO_COOKIE, result.token, SESSION_LIFETIME, secure=container.settings.cookie_secure
    )
    return User.model_validate(result.user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, container: ContainerDep) -> None:
    container.auth.logout(request.cookies.get(STUDIO_COOKIE))
    response.delete_cookie(STUDIO_COOKIE, path="/")


@router.get("/me")
def me(user: CurrentUser) -> User:
    return User.model_validate(user)
