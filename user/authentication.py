from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import DeviceUser


class DeviceAuthentication(BaseAuthentication):
    """
    Custom authentication class for device-based authentication.
    Expects device_id in the request headers.
    """

    def authenticate(self, request):
        """
        Authenticate the request based on device_id in headers.
        Expected header: X-Device-ID: <device_id>
        """
        device_id = request.headers.get('X-Device-ID')
        
        if not device_id:
            # Check if device_id is in query params (fallback, but not recommended)
            device_id = request.query_params.get('device_id')
        
        if not device_id:
            return None  # No authentication attempted
        
        try:
            user = DeviceUser.objects.get(device_id=device_id)
        except DeviceUser.DoesNotExist:
            raise AuthenticationFailed('Invalid device ID')
        
        if user.is_blocked:
            raise AuthenticationFailed('This device has been blocked')
        
        # Update last_active
        from django.utils import timezone
        user.last_active = timezone.now()
        user.save(update_fields=['last_active'])
        
        return (user, None)  # (user, auth) tuple

