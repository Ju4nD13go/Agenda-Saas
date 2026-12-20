from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.tenancy import membership_of

from .serializers import RegisterSerializer


@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(
            {'message': 'Usuario creado exitosamente', 'email': user.email},
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    """Who is logged in and what they can do, so the panel shows the right menu."""
    membership = membership_of(request.user)
    professional = membership.professional if membership else None
    return Response(
        {
            'email': request.user.email,
            'full_name': request.user.get_full_name(),
            'role': membership.role if membership else None,
            'business_name': membership.business.name if membership else None,
            'professional_id': professional.pk if professional else None,
        }
    )
