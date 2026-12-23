"""How the API describes itself in openapi.yaml, the source of the frontend's TypeScript client.

Each view says what it receives and returns with drf-spectacular's @extend_schema, placed above
@api_view. The errors are added here, the same way for every view, so no view has to list them.
"""

from drf_spectacular.openapi import AutoSchema
from rest_framework import serializers
from rest_framework.permissions import AllowAny


class ApiErrorSerializer(serializers.Serializer):
    """An error to show as it comes. Form errors come per field instead: {"email": ["…"]}."""

    error = serializers.CharField(required=False, help_text='Message for the person, in Spanish.')
    code = serializers.CharField(
        required=False, help_text='Set when the screen must react, e.g. "other_account".'
    )
    detail = serializers.CharField(
        required=False, help_text='From DRF itself: no session, or too many tries.'
    )


class MessageSerializer(serializers.Serializer):
    """A done action, with the sentence to show the person."""

    message = serializers.CharField()


class AgendaSchema(AutoSchema):
    """Adds the errors a view can answer, judged from how the view is set up."""

    def _get_response_bodies(self, direction='response'):
        responses = super()._get_response_bodies(direction)
        for code in self._error_codes():
            if code not in responses:
                responses[code] = self._get_response_for_code(
                    ApiErrorSerializer, code, direction=direction
                )
        return responses

    def _error_codes(self):
        codes = []
        has_body = self.method in ('POST', 'PUT', 'PATCH') and self.get_request_serializer()
        takes_input = has_body or any(
            getattr(param, 'location', None) == 'query' for param in self.get_override_parameters()
        )
        if takes_input:
            codes.append('400')  # a field to fix, or a rule the request breaks
        permissions = getattr(self.view, 'permission_classes', ())
        if not all(permission is AllowAny for permission in permissions):
            codes.append('401')  # no session, or it ended
            # The account can't do this, e.g. a professional on an owner-only page. Listed for
            # every view with a session: core.tenancy decides it inside the view, out of sight.
            codes.append('403')
        if '{' in self.path:
            codes.append('404')  # not found, or it belongs to another business
        if getattr(self.view, 'throttle_classes', ()):
            codes.append('429')  # too many tries: the screen says to wait
        return codes
