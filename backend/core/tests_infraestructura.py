from unittest import mock

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from config.middleware_proxy import IPRealDesdeProxy


class PruebasSalud(TestCase):
    CAMPOS = {'status', 'checks', 'database_ms', 'commit', 'started_at', 'time'}

    def test_salud_responde_ok_con_base_disponible(self):
        with mock.patch.dict('os.environ', {'GIT_SHA': 'abc1234'}):
            respuesta = self.client.get('/api/health/', HTTP_HOST='localhost')
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(set(cuerpo), self.CAMPOS)
        self.assertEqual(cuerpo['status'], 'ok')
        self.assertEqual(cuerpo['checks'], {'api': 'ok', 'database': 'ok'})
        self.assertGreaterEqual(cuerpo['database_ms'], 0)
        self.assertEqual(cuerpo['commit'], 'abc1234')
        self.assertTrue(cuerpo['time'].endswith('Z'))
        self.assertEqual(respuesta['Cache-Control'], 'no-store')

    def test_salud_sin_commit_configurado_indica_desconocido(self):
        with mock.patch.dict('os.environ', {'GIT_SHA': ''}):
            respuesta = self.client.get('/api/health/', HTTP_HOST='localhost')
        self.assertEqual(respuesta.json()['commit'], 'desconocido')

    def test_salud_responde_503_sin_detalles_si_la_base_falla(self):
        with mock.patch('config.salud.connection.cursor', side_effect=Exception('detalle interno')):
            respuesta = self.client.get('/api/health/', HTTP_HOST='localhost')
        self.assertEqual(respuesta.status_code, 503)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['status'], 'error')
        self.assertEqual(cuerpo['checks']['database'], 'unavailable')
        self.assertIsNone(cuerpo['database_ms'])
        self.assertNotIn('detalle interno', respuesta.content.decode())


class PruebasIPRealDesdeProxy(SimpleTestCase):
    def procesar(self, **meta):
        request = RequestFactory().get('/', **meta)
        IPRealDesdeProxy(lambda r: r)(request)
        return request.META['REMOTE_ADDR']

    @override_settings(CONFIAR_PROXY=False)
    def test_sin_proxy_de_confianza_ignora_el_encabezado(self):
        ip = self.procesar(REMOTE_ADDR='172.18.0.5', HTTP_X_FORWARDED_FOR='203.0.113.9')
        self.assertEqual(ip, '172.18.0.5')

    @override_settings(CONFIAR_PROXY=True)
    def test_con_proxy_usa_la_ultima_ip_agregada_por_caddy(self):
        ip = self.procesar(REMOTE_ADDR='172.18.0.5', HTTP_X_FORWARDED_FOR='1.2.3.4, 203.0.113.9')
        self.assertEqual(ip, '203.0.113.9')

    @override_settings(CONFIAR_PROXY=True)
    def test_con_proxy_sin_encabezado_conserva_remote_addr(self):
        ip = self.procesar(REMOTE_ADDR='172.18.0.5')
        self.assertEqual(ip, '172.18.0.5')
