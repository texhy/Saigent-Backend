from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response
from rest_framework import status
import logging

from .models import Business
from .serializers import RegisterSerializer, LoginSerializer, BusinessSerializer

logger = logging.getLogger(__name__)


def _normalize_keys(data):
    """Convert camelCase keys from the frontend to snake_case for the serializer."""
    mapping = {
        'businessType': 'business_type',
        'businessName': 'business_name',
        'shopifyStoreDomain': 'shopify_store_domain',
    }
    normalised = {}
    for key, value in data.items():
        normalised[mapping.get(key, key)] = value
    return normalised


@api_view(['POST'])
@authentication_classes([])
@permission_classes([])
def register(request):
    data = _normalize_keys(request.data)
    serializer = RegisterSerializer(data=data)
    if not serializer.is_valid():
        return Response(
            {'success': False, 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    business = serializer.save()
    request.session['session_id'] = str(business.session_id)
    request.session['business_id'] = business.id

    logger.info(f"Business registered: {business.email} (type={business.business_type}, session={business.session_id})")

    return Response(
        {
            'success': True,
            'message': 'Business registered successfully.',
            'business': BusinessSerializer(business).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@authentication_classes([])
@permission_classes([])
def login(request):
    data = _normalize_keys(request.data)
    serializer = LoginSerializer(data=data)
    if not serializer.is_valid():
        return Response(
            {'success': False, 'errors': serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    email = serializer.validated_data['email'].lower()
    password = serializer.validated_data['password']
    business_type = serializer.validated_data['business_type']

    try:
        business = Business.objects.get(email=email, business_type=business_type)
    except Business.DoesNotExist:
        return Response(
            {'success': False, 'message': 'Invalid email, business type, or password.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if not business.verify_password(password):
        return Response(
            {'success': False, 'message': 'Invalid email, business type, or password.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    if not business.is_active:
        return Response(
            {'success': False, 'message': 'This account has been deactivated.'},
            status=status.HTTP_403_FORBIDDEN,
        )

    request.session['session_id'] = str(business.session_id)
    request.session['business_id'] = business.id

    logger.info(f"Business logged in: {business.email} (session={business.session_id})")

    return Response(
        {
            'success': True,
            'message': 'Logged in successfully.',
            'business': BusinessSerializer(business).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['GET'])
def me(request):
    """Return the currently logged-in business, if any."""
    business_id = request.session.get('business_id')
    if not business_id:
        return Response(
            {'success': False, 'message': 'Not authenticated.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        business = Business.objects.get(id=business_id, is_active=True)
    except Business.DoesNotExist:
        return Response(
            {'success': False, 'message': 'Business not found.'},
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response(
        {
            'success': True,
            'business': BusinessSerializer(business).data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
def logout(request):
    """Clear the session (log out)."""
    request.session.flush()
    logger.info("Business logged out")
    return Response(
        {'success': True, 'message': 'Logged out successfully.'},
        status=status.HTTP_200_OK,
    )
