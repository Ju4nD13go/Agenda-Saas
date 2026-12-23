"""Reading JSON so that a strange body is a clear 400, never a server error."""

from rest_framework import parsers
from rest_framework.exceptions import ParseError


class JSONParser(parsers.JSONParser):
    """Python gives up on JSON nested thousands of times ('[[[[...') with a RecursionError.
    DRF only turns ValueError into a 400, so that body used to be a 500 (#28)."""

    def parse(self, stream, media_type=None, parser_context=None):
        try:
            return super().parse(stream, media_type, parser_context)
        except RecursionError:
            raise ParseError('Revisa los datos que enviaste.') from None
