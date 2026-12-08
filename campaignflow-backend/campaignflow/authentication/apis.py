from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django_ratelimit.decorators import ratelimit

from rest_framework import status
from rest_framework.response import Response

from campaignflow.core.apis import PublicApi, PrivateApi

from .constants import LOGIN_RATE_LIMIT, REGISTER_RATE_LIMIT, LOGIN_RATE_LIMIT_GROUP, REGISTER_RATE_LIMIT_GROUP, INVALID_CREDENTIALS_MESSAGE, LOGIN_RATE_LIMIT_MESSAGE, REGISTER_RATE_LIMIT_MESSAGE, AUTH_CACHE_CONTROL
from .serializers import RegisterInputSerializer, LoginInputSerializer, UserOutputSerializer
from .services import user_create, user_login, user_logout


class AuthenticationResponseMixin:
    @staticmethod
    def validate_input(*, serializer_class, data):
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def serialize_user(user):
        return UserOutputSerializer(instance=user).data

    @staticmethod
    def is_rate_limited(request):
        return getattr(request._request, "limited", False)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = AUTH_CACHE_CONTROL
        return response


class PublicAuthenticationApi(AuthenticationResponseMixin, PublicApi):
    pass


class PrivateAuthenticationApi(AuthenticationResponseMixin, PrivateApi):
    pass


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenApi(PublicAuthenticationApi):
    def get(self, request):
        return Response({"csrf_token": get_token(request._request)})


@method_decorator(csrf_protect, name="dispatch")
@method_decorator(ratelimit(group=REGISTER_RATE_LIMIT_GROUP, key="ip", rate=REGISTER_RATE_LIMIT, method="POST", block=False), name="dispatch")
class RegisterApi(PublicAuthenticationApi):
    def post(self, request):
        if self.is_rate_limited(request):
            return Response({"detail": REGISTER_RATE_LIMIT_MESSAGE}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        data = self.validate_input(serializer_class=RegisterInputSerializer, data=request.data)
        user = user_create(**data)

        return Response(self.serialize_user(user), status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
@method_decorator(ratelimit(group=LOGIN_RATE_LIMIT_GROUP, key="ip", rate=LOGIN_RATE_LIMIT, method="POST", block=False), name="dispatch")
class LoginApi(PublicAuthenticationApi):
    def post(self, request):
        if self.is_rate_limited(request):
            return Response({"detail": LOGIN_RATE_LIMIT_MESSAGE}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        data = self.validate_input(serializer_class=LoginInputSerializer, data=request.data)
        user = user_login(request=request._request, **data)

        if user is None:
            return Response({"detail": INVALID_CREDENTIALS_MESSAGE}, status=status.HTTP_401_UNAUTHORIZED)

        return Response(self.serialize_user(user), status=status.HTTP_200_OK)


class LogoutApi(PrivateAuthenticationApi):
    def post(self, request):
        user_logout(request=request._request)

        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentUserApi(PrivateAuthenticationApi):
    def get(self, request):
        return Response(self.serialize_user(request.user), status=status.HTTP_200_OK)