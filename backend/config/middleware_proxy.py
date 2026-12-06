from django.conf import settings


class IPRealDesdeProxy:
    """Reemplaza REMOTE_ADDR por la IP real del cliente cuando hay un proxy de confianza.

    Caddy descarta cualquier X-Forwarded-For enviado por el cliente y agrega la IP real
    al final, así que se toma el último valor. Solo se activa con DJANGO_CONFIAR_PROXY,
    porque sin proxy delante el encabezado podría ser falsificado por el cliente.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, 'CONFIAR_PROXY', False):
            reenviada = request.META.get('HTTP_X_FORWARDED_FOR', '')
            ip = reenviada.split(',')[-1].strip()
            if ip:
                request.META['REMOTE_ADDR'] = ip
        return self.get_response(request)
