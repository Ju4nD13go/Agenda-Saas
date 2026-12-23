import re
from datetime import datetime

from drf_spectacular.utils import extend_schema_serializer
from rest_framework import serializers

from businesses.serializers import (
    BusinessSerializer,
    PublicProfessionalSerializer,
    ServiceSerializer,
)

from .models import Appointment, Schedule, TimeBlock

BIGGEST_ID = 2**63 - 1  # ids are bigint: a larger number would be a database error
PHONE = 'Escribe un número de 10 dígitos, como 300 123 4567.'
PHONE_NEEDED = 'Escribe tu número de celular.'
NAME_NEEDED = 'Escribe tu nombre.'
WHEN = 'Elige una hora de la lista.'
# Spaces, dashes, dots and parentheses people type in phone numbers
PHONE_DECORATION = re.compile(r'[\s().-]')
# Colombian numbers have 10 digits: mobiles start with 3, landlines with 60
COLOMBIAN_NUMBER = re.compile(r'3[0-9]{9}|60[0-9]{8}')  # \d would also take ٣٠٠ or ３００


def parse_business_datetime(value, tz):
    """Parse an ISO 8601 string; a naive value is read as the business's local time."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    return parsed


def all_errors(message, *codes):
    return dict.fromkeys(('invalid', 'required', 'null', 'blank', *codes), message)


def choice(message):
    """An id picked from a list: anything else gets the same plain message."""
    return serializers.IntegerField(
        min_value=1,
        max_value=BIGGEST_ID,
        error_messages=all_errors(message, 'min_value', 'max_value', 'max_string_length'),
    )


def ten_digits(value):
    """'+57 300-123 4567' -> '3001234567'. Saved this way, a wa.me link is one step away."""
    digits = PHONE_DECORATION.sub('', value)
    if digits.startswith('+57'):
        digits = digits[3:]
    elif digits.startswith('57') and len(digits) == 12:
        digits = digits[2:]
    if not COLOMBIAN_NUMBER.fullmatch(digits):
        raise serializers.ValidationError(PHONE)
    return digits


@extend_schema_serializer(component_name='Booking')
class BookingRequestSerializer(serializers.Serializer):
    """What a client sends to book (issue #28): every wrong value is a 400 with a plain message,
    never a 500. The booking rules themselves live in services/availability.py."""

    professional_id = choice('Elige un profesional de la lista.')
    service_id = choice('Elige un servicio de la lista.')
    start_datetime = serializers.CharField(
        max_length=64, error_messages=all_errors(WHEN, 'max_length')
    )
    client_name = serializers.CharField(
        max_length=100,
        error_messages={
            **all_errors(NAME_NEEDED),
            'max_length': 'Escribe un nombre más corto (máximo 100 letras).',
        },
    )
    client_phone = serializers.CharField(
        max_length=30,
        error_messages={**all_errors(PHONE_NEEDED), 'invalid': PHONE, 'max_length': PHONE},
    )

    def validate_start_datetime(self, value):
        try:
            return parse_business_datetime(value, self.context['tz'])
        except ValueError:
            raise serializers.ValidationError(WHEN) from None

    def validate_client_phone(self, value):
        return ten_digits(value)


@extend_schema_serializer(component_name='PanelBooking')
class PanelBookingRequestSerializer(BookingRequestSerializer):
    """The owner's manual appointment: the same checks, plus a note only the team sees."""

    notes = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        error_messages={
            'invalid': 'Escribe la nota como texto.',
            'max_length': 'Escribe una nota más corta (máximo 500 letras).',
        },
    )


class ScheduleSerializer(serializers.ModelSerializer):
    day_name = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = Schedule
        fields = ('id', 'day_of_week', 'day_name', 'start_time', 'end_time', 'is_working')


class TimeBlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimeBlock
        fields = ('id', 'start_datetime', 'end_datetime', 'reason')


class AppointmentSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source='service.name', read_only=True)
    professional_name = serializers.CharField(
        source='professional.user.get_full_name', read_only=True
    )

    class Meta:
        model = Appointment
        fields = (
            'id',
            'client_name',
            'client_phone',
            'service',
            'service_name',
            'professional',
            'professional_name',
            'start_datetime',
            'end_datetime',
            'duration_minutes',
            'price',
            'status',
            'notes',
            'created_at',
        )
        read_only_fields = ('end_datetime', 'duration_minutes', 'price', 'created_at')


# --- Only to describe the API (openapi.yaml): these views build their answers by hand -------


class BookingPageSerializer(serializers.Serializer):
    """The public booking page: the team by name only, never their email or phone (rule 7)."""

    business = BusinessSerializer()
    services = ServiceSerializer(many=True)
    professionals = PublicProfessionalSerializer(many=True)


class FreeSlotsSerializer(serializers.Serializer):
    date = serializers.DateField()
    slots = serializers.ListField(
        child=serializers.CharField(), help_text='"HH:MM", in the business time zone.'
    )


class AppointmentChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Appointment.STATUS_CHOICES, required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class ReportSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    completed = serializers.IntegerField()
    cancelled = serializers.IntegerField()
    no_show = serializers.IntegerField()
    confirmed = serializers.IntegerField()
    no_show_rate = serializers.FloatField(help_text='Percent, one decimal.')
    completion_rate = serializers.FloatField(help_text='Percent, one decimal.')


class ReportRevenueSerializer(serializers.Serializer):
    total = serializers.FloatField(help_text='Completed appointments, at the price they had.')
    currency = serializers.CharField()


class TopServiceSerializer(serializers.Serializer):
    service__name = serializers.CharField()
    total = serializers.IntegerField()


class TopProfessionalSerializer(serializers.Serializer):
    professional__user__first_name = serializers.CharField()
    professional__user__last_name = serializers.CharField()
    total = serializers.IntegerField()


class ReportSerializer(serializers.Serializer):
    summary = ReportSummarySerializer()
    revenue = ReportRevenueSerializer()
    top_services = TopServiceSerializer(many=True)
    top_professionals = TopProfessionalSerializer(many=True)
