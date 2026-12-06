from contextlib import ExitStack
from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
import secrets
from django.test import TestCase,override_settings
from django.core.management import call_command
from django.core.management.base import CommandError
from core.models import Cuenta,Evento,Proyecto,Voto
from core.modelos_contenidos import ImagenProyecto
from core.imagenes_contenidos import AlmacenContenido

class PortfolioDemoGuards(TestCase):
    def environment(self):
        return {'PORTFOLIO_DEMO':'1','DEMO_ADMIN_EMAIL':'admin@portfolio.example.test','DEMO_STUDENT_EMAIL':'estudiante@campus.example.test',**{name:secrets.token_urlsafe(24) for name in ('DEMO_ADMIN_PASSWORD','DEMO_STUDENT_PASSWORD','DEMO_CLIENT_PASSWORD','DEMO_ENTREPRENEUR_PASSWORD')}}
    @override_settings(DEBUG=False)
    def test_demo_refuses_production(self):
        with patch.dict('os.environ',self.environment()):
            with self.assertRaises(CommandError):call_command('seed_demo',stdout=StringIO())
        self.assertEqual(Cuenta.objects.count(),0)
    @override_settings(DEBUG=True)
    def test_demo_refuses_existing_unrelated_data(self):
        person=Cuenta.objects.create_user('existing@owner.example.test')
        with patch.dict('os.environ',self.environment()):
            with self.assertRaises(CommandError):call_command('seed_demo',stdout=StringIO())
        self.assertEqual(list(Cuenta.objects.values_list('pk',flat=True)),[person.pk])
        self.assertEqual(Evento.objects.count(),0)
    @override_settings(DEBUG=True)
    def test_demo_repeat_preserves_accounts_votes_and_counts(self):
        with ExitStack() as stack:
            directory=stack.enter_context(TemporaryDirectory())
            stack.enter_context(patch.object(ImagenProyecto._meta.get_field('imagen'),'storage',AlmacenContenido(location=directory)))
            stack.enter_context(patch.dict('os.environ',self.environment()))
            call_command('seed_demo',stdout=StringIO())
            snapshot=(Cuenta.objects.count(),Evento.objects.count(),Proyecto.objects.count(),list(Voto.objects.order_by('pk').values_list('pk',flat=True)),list(Cuenta.objects.order_by('pk').values_list('password',flat=True)))
            call_command('seed_demo',stdout=StringIO())
            self.assertEqual(snapshot,(Cuenta.objects.count(),Evento.objects.count(),Proyecto.objects.count(),list(Voto.objects.order_by('pk').values_list('pk',flat=True)),list(Cuenta.objects.order_by('pk').values_list('password',flat=True))))
            self.assertEqual(snapshot[:3],(4,6,14))
            self.assertEqual(len(snapshot[3]),2)
