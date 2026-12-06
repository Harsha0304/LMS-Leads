from datetime import timedelta
import hashlib
import secrets
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.audit_logs.services import record_audit_log
from apps.common.encryption import decrypt_secret, encrypt_secret
from apps.memberships.models import OrganizationMembership, ProjectMembership
from apps.organizations.models import Organization
from apps.roles_permissions.models import Role
from apps.roles_permissions.permissions import (
    get_accessible_organizations,
    get_accessible_projects,
    get_effective_permissions,
    is_platform_admin,
    require_org_permission,
)
from .serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserCreateUpdateSerializer,
    UserProfileSerializer,
)
from .mfa import (
    build_otpauth_uri,
    generate_backup_codes,
    generate_totp_secret,
    issue_mfa_challenge_token,
    verify_and_consume_backup_code,
    verify_mfa_challenge_token,
    verify_totp_code,
)
from .tokens import PasswordResetToken

User = get_user_model()


def _verify_user_otp_or_backup(user, code: str) -> bool:
    if not code:
        return False
    secret = decrypt_secret(user.mfa_secret_encrypted)
    if secret and verify_totp_code(secret, code):
        return True
    return verify_and_consume_backup_code(user, code)


class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.user
        if user and user.mfa_enabled:
            otp_code = str(request.data.get("otp_code") or "").strip()
            if not _verify_user_otp_or_backup(user, otp_code):
                return Response(
                    {
                        "mfa_required": True,
                        "mfa_token": issue_mfa_challenge_token(str(user.id)),
                        "detail": "Multi-factor authentication verification code required.",
                    },
                    status=status.HTTP_200_OK,
                )
        user.last_active_at = timezone.now()
        user.save(update_fields=["last_active_at"])
        record_audit_log(
            actor=user,
            action="auth.login",
            entity_type="User",
            entity_id=str(user.id),
            request=request,
        )
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class MFAVerifyLoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    @extend_schema(summary="Complete MFA login challenge using TOTP or backup code")
    def post(self, request):
        mfa_token = str(request.data.get("mfa_token") or "").strip()
        otp_code = str(request.data.get("otp_code") or "").strip()
        user_id = verify_mfa_challenge_token(mfa_token)
        if not user_id:
            return Response(
                {"error": {"code": "invalid_mfa_token", "message": "MFA challenge expired or invalid."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = User.objects.filter(id=user_id, is_active=True).first()
        if not user or not _verify_user_otp_or_backup(user, otp_code):
            return Response(
                {"error": {"code": "invalid_otp", "message": "Invalid authentication or backup code."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        refresh = CustomTokenObtainPairSerializer.get_token(user)
        user.last_active_at = timezone.now()
        user.save(update_fields=["last_active_at"])
        record_audit_log(
            actor=user,
            action="auth.mfa_login_verified",
            entity_type="User",
            entity_id=str(user.id),
            request=request,
        )
        return Response(
            {
                "refresh": str(refresh),
                "access": str(refresh.access_token),
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class RefreshTokenView(TokenRefreshView):
    pass


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Logout and revoke refresh token")
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                return Response(
                    {"error": {"code": "invalid_token", "message": "Invalid or expired refresh token."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        record_audit_log(
            actor=request.user,
            action="auth.logout",
            entity_type="User",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Get authenticated user profile and accessible workspaces")
    def get(self, request):
        user = request.user
        orgs = get_accessible_organizations(user)
        projects = get_accessible_projects(user)

        org_memberships = {
            str(m.organization_id): m.role.code
            for m in OrganizationMembership.objects.select_related("role").filter(user=user, is_active=True)
        }
        proj_memberships = {
            str(m.project_id): {
                "role_code": m.role.code,
                "last_accessed_at": m.last_accessed_at,
            }
            for m in ProjectMembership.objects.select_related("role").filter(user=user, is_active=True)
        }

        org_list = [
            {
                "id": str(o.id),
                "name": o.name,
                "slug": o.slug,
                "code": o.code,
                "logo_url": o.logo_url,
                "white_label": (o.settings or {}).get("white_label", {}),
                "is_active": o.is_active,
                "role_code": "platform_super_admin" if is_platform_admin(user) else org_memberships.get(str(o.id)),
            }
            for o in orgs
        ]

        project_list = []
        for p in projects:
            pm = proj_memberships.get(str(p.id), {})
            role_code = pm.get("role_code") or org_memberships.get(str(p.organization_id))
            if is_platform_admin(user):
                role_code = "platform_super_admin"
            perms = sorted(get_effective_permissions(user, organization=p.organization, project=p))
            project_list.append(
                {
                    "id": str(p.id),
                    "organization_id": str(p.organization_id),
                    "organization_name": p.organization.name,
                    "name": p.name,
                    "slug": p.slug,
                    "code": p.code,
                    "is_active": p.is_active,
                    "role_code": role_code,
                    "permissions": perms,
                    "last_accessed_at": pm.get("last_accessed_at"),
                }
            )

        return Response(
            {
                "user": UserProfileSerializer(user).data,
                "organizations": org_list,
                "projects": project_list,
            }
        )

    @extend_schema(summary="Update authenticated user profile")
    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Change authenticated user's password")
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data["current_password"]):
            return Response(
                {"error": {"code": "invalid_password", "message": "Current password is incorrect."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])
        record_audit_log(
            actor=request.user,
            action="auth.change_password",
            entity_type="User",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response({"detail": "Password updated successfully."})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Request password reset token")
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            PasswordResetToken.objects.create(
                user=user,
                token_hash=token_hash,
                expires_at=timezone.now() + timedelta(hours=1),
            )
            record_audit_log(
                actor=user,
                action="auth.password_reset_requested",
                entity_type="User",
                entity_id=str(user.id),
                request=request,
            )
        return Response(
            {"detail": "If an account exists with that email, password reset instructions have been issued."}
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="Confirm password reset using token")
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token_hash = hashlib.sha256(serializer.validated_data["token"].encode("utf-8")).hexdigest()
        reset_obj = PasswordResetToken.objects.select_related("user").filter(token_hash=token_hash).first()
        if not reset_obj or not reset_obj.is_valid():
            return Response(
                {"error": {"code": "invalid_token", "message": "Invalid or expired reset token."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        reset_obj.user.set_password(serializer.validated_data["new_password"])
        reset_obj.user.save(update_fields=["password", "updated_at"])
        reset_obj.used_at = timezone.now()
        reset_obj.save(update_fields=["used_at"])
        record_audit_log(
            actor=reset_obj.user,
            action="auth.password_reset_completed",
            entity_type="User",
            entity_id=str(reset_obj.user.id),
            request=request,
        )
        return Response({"detail": "Password has been reset successfully."})


class MFASetupView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Initialize TOTP MFA secret and otpauth provisioning URI")
    def post(self, request):
        secret = generate_totp_secret()
        request.user.mfa_secret_encrypted = encrypt_secret(secret)
        request.user.save(update_fields=["mfa_secret_encrypted"])
        return Response(
            {
                "secret": secret,
                "otpauth_uri": build_otpauth_uri(email=request.user.email, secret=secret),
            }
        )


class MFAConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Confirm TOTP MFA code and generate one-time backup codes")
    def post(self, request):
        otp_code = str(request.data.get("otp_code") or "").strip()
        secret = decrypt_secret(request.user.mfa_secret_encrypted)
        if not secret or not verify_totp_code(secret, otp_code):
            return Response(
                {"error": {"code": "invalid_otp", "message": "Invalid 6-digit authenticator code."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        plain_codes, hashed_codes = generate_backup_codes(8)
        request.user.mfa_enabled = True
        request.user.mfa_backup_codes = hashed_codes
        request.user.save(update_fields=["mfa_enabled", "mfa_backup_codes"])
        record_audit_log(
            actor=request.user,
            action="auth.mfa_enabled",
            entity_type="User",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response({"mfa_enabled": True, "backup_codes": plain_codes})


class MFADisableView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Disable TOTP MFA after verifying password and OTP/backup code")
    def post(self, request):
        password = str(request.data.get("password") or "")
        otp_code = str(request.data.get("otp_code") or "").strip()
        if not request.user.check_password(password):
            return Response(
                {"error": {"code": "invalid_password", "message": "Current password is incorrect."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if request.user.mfa_enabled and not _verify_user_otp_or_backup(request.user, otp_code):
            return Response(
                {"error": {"code": "invalid_otp", "message": "Valid MFA or backup code required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        request.user.mfa_enabled = False
        request.user.mfa_secret_encrypted = ""
        request.user.mfa_backup_codes = []
        request.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted", "mfa_backup_codes"])
        record_audit_log(
            actor=request.user,
            action="auth.mfa_disabled",
            entity_type="User",
            entity_id=str(request.user.id),
            request=request,
        )
        return Response({"mfa_enabled": False})


class UserManagementViewSet(viewsets.ModelViewSet):
    """Manage users within permitted organization boundaries."""

    serializer_class = UserCreateUpdateSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["email", "full_name", "job_title"]
    ordering_fields = ["full_name", "email", "date_joined"]

    def get_queryset(self):
        user = self.request.user
        org_id = self.request.query_params.get("organization_id")
        if is_platform_admin(user):
            qs = User.objects.all()
            if org_id:
                qs = qs.filter(organization_memberships__organization_id=org_id).distinct()
            return qs

        admin_org_ids = OrganizationMembership.objects.filter(
            user=user,
            is_active=True,
            role__permissions__code="user.view",
        ).values_list("organization_id", flat=True)

        qs = User.objects.filter(organization_memberships__organization_id__in=admin_org_ids).distinct()
        if org_id:
            if str(org_id) not in {str(oid) for oid in admin_org_ids}:
                return User.objects.none()
            qs = qs.filter(organization_memberships__organization_id=org_id)
        return qs

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        org_id = serializer.validated_data.pop("organization_id", None)
        role_code = serializer.validated_data.pop("role_code", None)
        password = serializer.validated_data.pop("password", None)
        make_platform_admin = serializer.validated_data.get("is_platform_admin", False)

        if make_platform_admin and not is_platform_admin(request.user):
            raise PermissionDenied("Only a Platform Super Admin can create platform admin users.")

        org = None
        if org_id:
            org = Organization.objects.filter(id=org_id).first()
            if not org:
                raise ValidationError({"organization_id": "Organization not found."})
            require_org_permission(request.user, org, "user.manage")
        elif not is_platform_admin(request.user):
            raise ValidationError({"organization_id": "Organization ID is required."})

        user = User.objects.create_user(
            email=serializer.validated_data["email"],
            password=password or secrets.token_urlsafe(16),
            full_name=serializer.validated_data["full_name"],
            phone=serializer.validated_data.get("phone", ""),
            job_title=serializer.validated_data.get("job_title", ""),
            timezone=serializer.validated_data.get("timezone", "UTC"),
            is_active=serializer.validated_data.get("is_active", True),
            is_platform_admin=make_platform_admin,
        )

        if org:
            target_role_code = role_code or "client_viewer"
            if target_role_code == "platform_super_admin" and not is_platform_admin(request.user):
                raise PermissionDenied("Cannot assign platform_super_admin role.")
            role = Role.objects.filter(code=target_role_code).first()
            if not role:
                raise ValidationError({"role_code": f"Unknown role: {target_role_code}"})
            OrganizationMembership.objects.create(
                user=user,
                organization=org,
                role=role,
                invited_by=request.user,
            )

        record_audit_log(
            actor=request.user,
            organization=org,
            action="user.created",
            entity_type="User",
            entity_id=str(user.id),
            request=request,
            metadata={"email": user.email, "role_code": role_code},
        )
        return Response(UserCreateUpdateSerializer(user).data, status=status.HTTP_201_CREATED)

    def perform_update(self, serializer):
        target_user = self.get_object()
        if not is_platform_admin(self.request.user):
            # Ensure target belongs to an organization where actor has user.manage
            actor_orgs = set(
                OrganizationMembership.objects.filter(
                    user=self.request.user,
                    is_active=True,
                    role__permissions__code="user.manage",
                ).values_list("organization_id", flat=True)
            )
            target_orgs = set(
                OrganizationMembership.objects.filter(user=target_user).values_list("organization_id", flat=True)
            )
            if not actor_orgs.intersection(target_orgs):
                raise PermissionDenied("You do not have permission to update this user.")
            if serializer.validated_data.get("is_platform_admin"):
                raise PermissionDenied("Only a Platform Super Admin can grant platform admin access.")

        password = serializer.validated_data.pop("password", None)
        serializer.validated_data.pop("organization_id", None)
        serializer.validated_data.pop("role_code", None)
        user = serializer.save()
        if password:
            user.set_password(password)
            user.save(update_fields=["password"])
        record_audit_log(
            actor=self.request.user,
            action="user.updated",
            entity_type="User",
            entity_id=str(user.id),
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="reset-password")
    def admin_reset_password(self, request, pk=None):
        target_user = self.get_object()
        new_password = request.data.get("new_password")
        if not new_password or len(new_password) < 8:
            raise ValidationError({"new_password": "Password must be at least 8 characters."})
        if not is_platform_admin(request.user):
            actor_orgs = set(
                OrganizationMembership.objects.filter(
                    user=request.user,
                    is_active=True,
                    role__permissions__code="user.manage",
                ).values_list("organization_id", flat=True)
            )
            target_orgs = set(
                OrganizationMembership.objects.filter(user=target_user).values_list("organization_id", flat=True)
            )
            if not actor_orgs.intersection(target_orgs):
                raise PermissionDenied("You do not have permission to reset this user's password.")
        target_user.set_password(new_password)
        target_user.save(update_fields=["password", "updated_at"])
        record_audit_log(
            actor=request.user,
            action="user.admin_password_reset",
            entity_type="User",
            entity_id=str(target_user.id),
            request=request,
        )
        return Response({"detail": "Password reset successfully."})
