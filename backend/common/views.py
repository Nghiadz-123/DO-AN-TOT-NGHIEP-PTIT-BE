from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse
from rest_framework.exceptions import NotAcceptable, NotFound
from rest_framework.negotiation import DefaultContentNegotiation

DOWNLOAD_PARAMETER = OpenApiParameter('download', OpenApiTypes.BOOL, description='1: tải về thay vì xem trực tiếp')
FILE_RESPONSE = {(200, 'application/octet-stream'): OpenApiResponse(OpenApiTypes.BINARY)}


class FileContentNegotiation(DefaultContentNegotiation):
    def select_renderer(self, request, renderers, format_suffix=None):
        try:
            return super().select_renderer(request, renderers, format_suffix)
        except NotAcceptable:
            return renderers[0], renderers[0].media_type


def validated_body(request, serializer_class, *, instance=None, partial=False, context=None):
    serializer = serializer_class(
        instance, data=request.data, partial=partial, context={'request': request, **(context or {})}
    )
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def validated_query(request, serializer_class):
    serializer = serializer_class(data=request.query_params, context={'request': request})
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def file_response(request, file, *, filename, content_type, not_found_message):
    if not file or not file.storage.exists(file.name):
        raise NotFound(not_found_message)
    return FileResponse(
        file.open('rb'),
        as_attachment=request.query_params.get('download') in ('1', 'true'),
        filename=filename,
        content_type=content_type,
    )
