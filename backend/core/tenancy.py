"""The one place that decides which business a panel request works on (rule 1).

Every panel view uses @business_view. It finds the caller's membership and sets
`request.business` and `request.membership`; views never look the business up themselves and
never accept a business id from the client.

Owners can do everything in their business. A professional (staff) can only use the methods a
view lists in `staff_can`, and only on their own agenda: use `professionals_of` and `agenda_of`
to get the rows the caller may touch. Anything not listed is owner-only, so forgetting to list a
method denies access instead of leaking data.
"""

from functools import wraps

from rest_framework import status
from rest_framework.response import Response

from businesses.models import Membership, Professional

NO_BUSINESS = 'No tienes un negocio registrado'
OWNER_ONLY = 'Solo el dueño del negocio puede hacer esto.'


def membership_of(user):
    """The caller's membership, with `.professional` set for staff; None if they have no access.
    A professional deactivated by the owner loses access to the panel."""
    membership = Membership.objects.select_related('business').filter(user=user).first()
    if membership is None:
        return None
    membership.professional = Professional.objects.filter(
        user=user, business=membership.business, is_active=True
    ).first()
    if membership.role == Membership.STAFF and membership.professional is None:
        return None
    return membership


def is_owner(request):
    return request.membership.role == Membership.OWNER


def business_view(staff_can=()):
    """Put it under @api_view and @permission_classes([IsAuthenticated])."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            membership = membership_of(request.user)
            if membership is None:
                return Response({'error': NO_BUSINESS}, status=status.HTTP_404_NOT_FOUND)
            request.membership = membership
            request.business = membership.business
            if not is_owner(request) and request.method not in staff_can:
                return Response({'error': OWNER_ONLY}, status=status.HTTP_403_FORBIDDEN)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def professionals_of(request):
    """Professionals the caller may act on: all of the business for owners, only themselves
    for staff."""
    professionals = request.business.professionals.all()
    if is_owner(request):
        return professionals
    return professionals.filter(pk=request.membership.professional.pk)


def agenda_of(request):
    """Appointments the caller may see: the whole business for owners, their own for staff."""
    appointments = request.business.appointments.all()
    if is_owner(request):
        return appointments
    return appointments.filter(professional=request.membership.professional)
