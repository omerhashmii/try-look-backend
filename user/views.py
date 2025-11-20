from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.utils import timezone
from datetime import date

from .models import (
    DeviceUser,
    DeviceCredit,
    SubscriptionPlan,
    DeviceSubscription,
    DailyCreditClaim,
    CreditTransaction,
    ImageEnhancementJob
)
from .serializers import (
    DeviceUserSerializer,
    RegisterDeviceSerializer,
    DeviceCreditSerializer,
    SubscriptionPlanSerializer,
    DeviceSubscriptionSerializer,
    DailyCreditClaimSerializer,
    CreditTransactionSerializer,
    ImageEnhancementJobSerializer
)
from .authentication import DeviceAuthentication


# ======================================================================
# 1. DeviceUserViewSet
# ======================================================================
class DeviceUserViewSet(viewsets.GenericViewSet):
    """
    Handles device registration and user profile retrieval.
    """

    queryset = DeviceUser.objects.all()
    serializer_class = DeviceUserSerializer

    def get_permissions(self):
        """Allow anyone to register, require auth for other actions"""
        if self.action == 'register':
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_authenticators(self):
        """Use device-based authentication"""
        return [DeviceAuthentication()]

    # ------------------------------
    # Device Registration / Login
    # ------------------------------
    @action(detail=False, methods=['post'], permission_classes=[AllowAny])
    def register(self, request):
        """
        POST /api/user/register/
        Registers a device or retrieves an existing device user.
        Returns user info + credit balance.
        """
        serializer = RegisterDeviceSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            user_serializer = DeviceUserSerializer(user)

            # Get credit balance
            try:
                credit_balance = user.credit_balance
                credit_data = DeviceCreditSerializer(credit_balance).data
            except DeviceCredit.DoesNotExist:
                credit_data = None

            return Response({
                'user': user_serializer.data,
                'credits': credit_data,
                'message': 'Device registered successfully'
            }, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # ------------------------------
    # Get Current Authenticated User
    # ------------------------------
    @action(detail=False, methods=['get'])
    def me(self, request):
        """
        GET /api/user/me/
        Returns authenticated user's profile, credit balance, and active subscription.
        """
        user = request.user
        serializer = DeviceUserSerializer(user)

        # Get credit balance
        try:
            credit_balance = user.credit_balance
            credit_data = DeviceCreditSerializer(credit_balance).data
        except DeviceCredit.DoesNotExist:
            credit_data = None

        # Get active subscription
        active_subscription = user.get_active_subscription()
        subscription_data = None
        if active_subscription:
            subscription_data = DeviceSubscriptionSerializer(active_subscription).data

        return Response({
            'user': serializer.data,
            'credits': credit_data,
            'active_subscription': subscription_data
        })


# ======================================================================
# 2. CreditViewSet
# ======================================================================
class CreditViewSet(viewsets.GenericViewSet):
    """
    Handles credit wallet operations: view balance, recent transactions, daily claims.
    """

    serializer_class = DeviceCreditSerializer
    permission_classes = [IsAuthenticated]

    def get_authenticators(self):
        return [DeviceAuthentication()]

    # ------------------------------
    # Get Credit Balance + Recent Transactions
    # ------------------------------
    @action(detail=False, methods=['get'])
    def get_credits(self, request):
        """
        GET /api/user/credits/
        Returns user's current credit balance and recent 10 transactions.
        """
        user = request.user
        try:
            credit_balance = user.credit_balance
            serializer = DeviceCreditSerializer(credit_balance)

            # Fetch recent transactions
            recent_transactions = CreditTransaction.objects.filter(user=user)[:10]
            transaction_serializer = CreditTransactionSerializer(recent_transactions, many=True)

            return Response({
                'balance': serializer.data,
                'recent_transactions': transaction_serializer.data
            })

        except DeviceCredit.DoesNotExist:
            return Response({'error': 'Credit balance not found'}, status=status.HTTP_404_NOT_FOUND)

    # ------------------------------
    # Claim Daily Credits
    # ------------------------------
    @action(detail=False, methods=['post'])
    def claim_daily(self, request):
        """
        POST /api/user/credits/claim/
        User can claim daily free credits (once per day).
        """
        user = request.user
        today = date.today()

        # Check if claimed today
        if DailyCreditClaim.objects.filter(user=user, date=today).exists():
            return Response({'error': 'Daily credits already claimed today'}, status=status.HTTP_400_BAD_REQUEST)

        DAILY_CREDITS = 5
        # Ensure user has credit balance
        try:
            credit_balance = user.credit_balance
        except DeviceCredit.DoesNotExist:
            credit_balance = DeviceCredit.objects.create(user=user, credits=0)

        # Add daily credits
        credit_balance.add_credits(DAILY_CREDITS, reason='DAILY_REWARD')

        # Record the daily claim
        DailyCreditClaim.objects.create(user=user, date=today, credits_given=DAILY_CREDITS)

        serializer = DeviceCreditSerializer(credit_balance)
        return Response({
            'message': f'{DAILY_CREDITS} credits claimed successfully',
            'balance': serializer.data
        })


# ======================================================================
# 3. SubscriptionViewSet
# ======================================================================
class SubscriptionViewSet(viewsets.GenericViewSet):
    """
    Handles subscription plans: list plans, subscribe, get active subscription.
    """

    queryset = SubscriptionPlan.objects.all()
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [IsAuthenticated]

    def get_authenticators(self):
        return [DeviceAuthentication()]

    # ------------------------------
    # List All Plans
    # ------------------------------
    @action(detail=False, methods=['get'])
    def plans(self, request):
        """
        GET /api/user/subscription/plans/
        Returns all available subscription plans.
        """
        plans = SubscriptionPlan.objects.all()
        serializer = SubscriptionPlanSerializer(plans, many=True)
        return Response(serializer.data)

    # ------------------------------
    # Subscribe to a Plan
    # ------------------------------
    @action(detail=False, methods=['post'])
    def subscribe(self, request):
        """
        POST /api/user/subscription/subscribe/
        Subscribe to a plan and optionally provide platform transaction ID.
        """
        user = request.user
        data = request.data.copy()
        data['user'] = user.id

        serializer = DeviceSubscriptionSerializer(data=data, context={'request': request})
        if serializer.is_valid():
            subscription = serializer.save(user=user)
            return Response({
                'message': 'Subscription activated successfully',
                'subscription': DeviceSubscriptionSerializer(subscription).data
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # ------------------------------
    # Get Active Subscription
    # ------------------------------
    @action(detail=False, methods=['get'])
    def active(self, request):
        """
        GET /api/user/subscription/active/
        Returns user's currently active subscription.
        """
        user = request.user
        active_subscription = user.get_active_subscription()

        if active_subscription:
            serializer = DeviceSubscriptionSerializer(active_subscription)
            return Response(serializer.data)

        return Response({'message': 'No active subscription'}, status=status.HTTP_404_NOT_FOUND)


# ======================================================================
# 4. ImageEnhancementJobViewSet
# ======================================================================
class ImageEnhancementJobViewSet(viewsets.ModelViewSet):
    """
    Handles AI image enhancement jobs: create, list, retrieve jobs.
    """

    serializer_class = ImageEnhancementJobSerializer
    permission_classes = [IsAuthenticated]

    def get_authenticators(self):
        return [DeviceAuthentication()]

    def get_queryset(self):
        """Return only the authenticated user's jobs."""
        return ImageEnhancementJob.objects.filter(user=self.request.user)

    # ------------------------------
    # Create Job
    # ------------------------------
    def create(self, request, *args, **kwargs):
        """
        POST /api/user/enhance/
        Create a new image enhancement job. Deducts credits automatically.
        """
        data = request.data.copy()
        data['user'] = request.user.id

        serializer = self.get_serializer(data=data)
        if serializer.is_valid():
            job = serializer.save(user=request.user)

            # TODO: Trigger async task to process the image
            # process_image_task.delay(job.id)

            return Response({
                'message': 'Enhancement job created successfully',
                'job': ImageEnhancementJobSerializer(job).data
            }, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # ------------------------------
    # List Jobs
    # ------------------------------
    def list(self, request, *args, **kwargs):
        """
        GET /api/user/enhance/
        List all image enhancement jobs of the authenticated user.
        """
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    # ------------------------------
    # Retrieve Job Details
    # ------------------------------
    def retrieve(self, request, *args, **kwargs):
        """
        GET /api/user/enhance/<id>/
        Get details of a specific job.
        """
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
