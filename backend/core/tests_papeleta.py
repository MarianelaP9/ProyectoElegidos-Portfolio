from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from django.db import connections
from django.db.models.signals import post_save
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from .models import Cuenta, Evento, PeriodoAcademico, Proyecto, Voto
from .servicios_papeleta import registrar_papeleta
from .servicios_votacion import ErrorVotacion, registrar_voto
from .tests_votacion import AJUSTES


class DatosPapeleta:
    def setUp(self):
        self.periodo = PeriodoAcademico.objects.create(codigo='DOBLE', nombre='Muestra')
        self.cuenta = Cuenta.objects.create_user('papeleta@example.invalid', nombre_visible='Invitada Confirmada', rol='client', validado=True)
        self.eventos = {}
        self.proyectos = {}
        for clave, titulo in [('consultoria', 'Consultoría Informática'), ('especialidad', 'Especialidad III')]:
            evento = Evento.objects.create(periodo_academico=self.periodo, titulo=titulo, descripcion='Ensayo', estado_publicacion='published', votacion_abre=timezone.now()-timedelta(hours=1), votacion_cierra=timezone.now()+timedelta(hours=1))
            self.eventos[clave] = evento
            self.proyectos[clave] = Proyecto.objects.create(evento=evento, titulo=titulo+' proyecto', resumen='Ensayo', descripcion='Ensayo', estado_publicacion='published', es_elegible=True)
        self.seleccion = {k: str(p.pk) for k,p in self.proyectos.items()}
        self.url = f'/api/events/{self.eventos["consultoria"].pk}/ballot/'
        self.clave = uuid4()
        self.client.force_login(self.cuenta)

    def enviar(self, seleccion=None, clave=None, client=None):
        return (client or self.client).post(self.url+'votes/', seleccion if seleccion is not None else self.seleccion, content_type='application/json', HTTP_IDEMPOTENCY_KEY=str(clave or self.clave))


@override_settings(**AJUSTES)
class PruebasPapeleta(DatosPapeleta, TestCase):
    def test_feria_se_incorpora_y_admite_completar_una_papeleta_anterior(self):
        self.assertEqual(self.enviar().status_code, 201)
        feria = Evento.objects.create(
            periodo_academico=self.periodo,
            titulo='Fundamentos de IoT',
            estado_publicacion='published',
            votacion_abre=timezone.now() - timedelta(hours=1),
            votacion_cierra=timezone.now() + timedelta(hours=1),
            control_votacion='closed',
        )
        proyecto = Proyecto.objects.create(
            evento=feria, titulo='Nodo IoT', resumen='Nodo', descripcion='Prototipo',
            estado_publicacion='published', es_elegible=True,
        )
        origen_feria = self.client.get(f'/api/events/{feria.pk}/ballot/').json()
        self.assertEqual([c['key'] for c in origen_feria['categories']], ['consultoria', 'especialidad', 'iot'])
        self.assertFalse(origen_feria['completed'])
        self.assertFalse(origen_feria['can_vote'])
        self.assertEqual(self.enviar().status_code, 400)
        self.seleccion['iot'] = str(proyecto.pk)
        clave_nueva = uuid4()
        self.assertEqual(self.enviar(clave=clave_nueva).status_code, 409)
        self.assertEqual(Voto.objects.count(), 2)

        auditor = Cuenta.objects.create_user('auditor-iot@example.invalid', es_auditor=True)
        self.client.force_login(auditor)
        control = self.client.get('/api/gestion-votacion/').json()
        self.assertIn('iot', {evento['category'] for evento in control['events']})
        url_control = f'/api/gestion-votacion/{feria.pk}/'
        self.assertEqual(self.client.post(url_control, {'action': 'open'}, content_type='application/json').status_code, 200)
        self.assertEqual(self.client.get('/api/auditoria/votos/iot/').status_code, 200)

        self.client.force_login(self.cuenta)
        anteriores = set(Voto.objects.values_list('pk', flat=True))
        respuesta = self.enviar(clave=clave_nueva)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertTrue(respuesta.json()['completed'])
        self.assertEqual(Voto.objects.count(), 3)
        self.assertEqual(Voto.objects.exclude(evento=feria).filter(pk__in=anteriores).count(), 2)
        self.assertEqual(self.enviar(clave=clave_nueva).status_code, 200)

    def test_invitado_y_estudiante_confirmados_pueden_votar_sin_perfil_academico(self):
        for rol in ('client', 'student'):
            with self.subTest(rol=rol):
                cuenta = Cuenta.objects.create_user(rol+'@example.invalid', rol=rol, validado=True, nombre_visible='Votante '+rol)
                self.client.force_login(cuenta)
                antes = self.client.get(self.url)
                self.assertEqual(antes.status_code, 200)
                self.assertTrue(antes.json()['can_vote'])
                self.assertEqual(antes.json()['display_name'], 'Votante '+rol)
                respuesta = self.enviar()
                self.assertEqual(respuesta.status_code, 201, respuesta.content)
                self.assertTrue(respuesta.json()['completed'])
                self.assertFalse(respuesta.json()['can_vote'])
                self.assertEqual(Voto.objects.filter(cuenta=cuenta).count(), 2)
                self.assertEqual({c['vote']['project_id'] for c in respuesta.json()['categories']}, set(self.seleccion.values()))

    def test_recarga_replay_y_nuevo_envio_no_duplican(self):
        original = self.enviar()
        self.assertEqual(original.status_code, 201)
        self.assertEqual(self.enviar().status_code, 200)
        self.assertEqual(self.enviar(clave=uuid4()).json()['error']['code'], 'ALREADY_VOTED')
        resumen = self.client.get(self.url)
        self.assertEqual(resumen.json(), original.json())
        self.assertEqual(resumen['Cache-Control'], 'no-store')
        self.assertEqual(Voto.objects.count(), 2)

    def test_no_puede_modificar_voto_registrado(self):
        self.enviar()
        otro = Proyecto.objects.create(evento=self.eventos['consultoria'], titulo='Otro', resumen='Otro', descripcion='Otro', estado_publicacion='published', es_elegible=True)
        respuesta = self.enviar({**self.seleccion,'consultoria':str(otro.pk)})
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(Voto.objects.get(cuenta=self.cuenta, evento=self.eventos['consultoria']).proyecto_id, self.proyectos['consultoria'].pk)

    def test_una_categoria_invalida_revierte_ambas(self):
        for seleccion in ({**self.seleccion,'especialidad':str(uuid4())}, {k:self.seleccion['consultoria'] for k in self.seleccion}):
            self.assertEqual(self.enviar(seleccion).status_code, 404)
            self.assertFalse(Voto.objects.exists())
        self.proyectos['especialidad'].es_elegible = False
        self.proyectos['especialidad'].save()
        self.assertEqual(self.enviar().status_code, 422)
        self.assertFalse(Voto.objects.exists())

    def test_error_al_guardar_segunda_eleccion_no_deja_voto_parcial(self):
        def fallar(sender, instance, **kwargs):
            if instance.evento_id == self.eventos['especialidad'].pk:
                raise RuntimeError('Fallo simulado')
        post_save.connect(fallar, sender=Voto)
        try:
            self.assertEqual(self.enviar().status_code, 500)
            self.assertFalse(Voto.objects.exists())
        finally:post_save.disconnect(fallar, sender=Voto)

    def test_no_confirmado_no_puede_votar_aunque_sea_admin(self):
        self.cuenta.validado = False
        self.cuenta.is_staff = self.cuenta.is_superuser = True
        self.cuenta.save()
        self.assertFalse(self.client.get(self.url).json()['can_vote'])
        self.assertEqual(self.enviar().status_code, 403)
        self.assertFalse(Voto.objects.exists())

    def test_horarios_se_validan_en_servidor_y_no_se_carga_solo_un_voto(self):
        for cambios in ({'votacion_cierra':timezone.now()}, {'votacion_abre':timezone.now()+timedelta(minutes=10), 'votacion_cierra':timezone.now()+timedelta(hours=1)}):
            Evento.objects.filter(pk=self.eventos['especialidad'].pk).update(**cambios)
            self.assertFalse(self.client.get(self.url).json()['can_vote'])
            self.assertEqual(self.enviar().status_code, 409)
            self.assertFalse(Voto.objects.exists())

    def test_autenticacion_csrf_y_seleccion_estricta(self):
        self.assertEqual(Client().get(self.url).status_code, 401)
        self.assertEqual(self.enviar(client=Client()).status_code, 401)
        seguro = Client(enforce_csrf_checks=True);seguro.force_login(self.cuenta)
        self.assertEqual(self.enviar(client=seguro).status_code, 403)
        for cuerpo in ({}, {'consultoria':self.seleccion['consultoria']}, {**self.seleccion,'user_id':str(uuid4())}, {**self.seleccion,'especialidad':[]}):
            self.assertEqual(self.enviar(cuerpo).status_code, 400)
        self.assertFalse(Voto.objects.exists())

    def test_resumen_solo_del_usuario_actual_incluso_despues_del_cierre(self):
        self.enviar()
        Evento.objects.all().update(votacion_cierra=timezone.now())
        self.assertTrue(self.client.get(self.url).json()['completed'])
        otro = Cuenta.objects.create_user('otro@example.invalid', validado=True)
        self.client.force_login(otro)
        resumen = self.client.get(self.url).json()
        self.assertFalse(resumen['completed'])
        self.assertTrue(all(c['vote'] is None for c in resumen['categories']))

    def test_voto_antiguo_se_conserva_y_solo_completa_la_categoria_pendiente(self):
        anterior = Voto.objects.create(cuenta=self.cuenta,evento=self.eventos['consultoria'],proyecto=self.proyectos['consultoria'],clave_idempotencia=uuid4(),tipo_votante='client')
        Evento.objects.filter(pk=self.eventos['consultoria'].pk).update(votacion_cierra=timezone.now())
        self.assertTrue(self.client.get(self.url).json()['can_vote'])
        self.assertEqual(self.enviar().status_code, 201)
        self.assertEqual(Voto.objects.count(), 2)
        self.assertTrue(Voto.objects.filter(pk=anterior.pk).exists())

    def test_voto_individual_con_otra_convocatoria_cerrada(self):
        Evento.objects.filter(pk=self.eventos['especialidad'].pk).update(control_votacion='closed')
        datos = self.client.get(self.url).json()
        self.assertFalse(datos['can_vote'])
        self.assertEqual([c['can_vote'] for c in datos['categories']], [True, False])

        def votar_individual(categoria, proyecto, clave):
            return self.client.post(
                f'/api/events/{self.eventos[categoria].pk}/votes/',
                {'project_id': proyecto}, content_type='application/json', HTTP_IDEMPOTENCY_KEY=str(clave),
            )

        proyecto = self.seleccion['consultoria']
        self.assertEqual(votar_individual('especialidad', self.seleccion['especialidad'], self.clave).status_code, 409)
        self.assertEqual(votar_individual('consultoria', proyecto, self.clave).status_code, 201)
        self.assertEqual(votar_individual('consultoria', proyecto, self.clave).status_code, 200)
        self.assertEqual(votar_individual('consultoria', proyecto, uuid4()).status_code, 409)
        datos = self.client.get(self.url).json()
        self.assertEqual(datos['categories'][0]['vote']['project_id'], proyecto)
        self.assertEqual([c['can_vote'] for c in datos['categories']], [False, False])
        self.assertEqual(Voto.objects.count(), 1)

        Evento.objects.filter(pk=self.eventos['especialidad'].pk).update(control_votacion='open')
        self.assertEqual(self.enviar(clave=uuid4()).status_code, 201)
        self.assertEqual(Voto.objects.count(), 2)

    def test_auditor_no_puede_votar_por_ninguna_via(self):
        self.cuenta.es_auditor = True
        self.cuenta.save()
        datos = self.client.get(self.url).json()
        self.assertFalse(datos['can_vote'])
        self.assertTrue(all(not c['can_vote'] for c in datos['categories']))
        respuesta = self.client.post(
            f'/api/events/{self.eventos["consultoria"].pk}/votes/',
            {'project_id': self.seleccion['consultoria']}, content_type='application/json',
            HTTP_IDEMPOTENCY_KEY=str(self.clave),
        )
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(self.enviar().status_code, 403)
        self.assertFalse(Voto.objects.exists())

    def test_no_mezcla_periodos_y_falla_si_hay_convocatorias_ambiguas(self):
        Evento.objects.filter(pk=self.eventos['especialidad'].pk).update(estado_publicacion='hidden')
        datos = self.client.get(self.url).json()
        self.assertEqual([c['key'] for c in datos['categories']], ['consultoria'])
        Evento.objects.filter(pk=self.eventos['especialidad'].pk).update(estado_publicacion='published', titulo='Especialidad 03')
        self.assertEqual(self.client.get(self.url).status_code, 200)
        e=self.eventos['especialidad'];e.pk=uuid4();e.save()
        self.assertEqual(self.client.get(self.url).status_code, 409)


@override_settings(**AJUSTES)
class ConcurrenciaPapeleta(DatosPapeleta, TransactionTestCase):
    def test_envios_individual_y_conjunto_con_elecciones_distintas(self):
        barrera = Barrier(2)
        evento = self.eventos['consultoria']
        otro = Proyecto.objects.create(
            evento=evento, titulo='Otro', descripcion='Otro', resumen='Otro',
            estado_publicacion='published', es_elegible=True,
        )
        seleccion = {k: p.pk for k, p in self.proyectos.items()}

        def competir(operacion, **datos):
            try:
                barrera.wait(timeout=10)
                operacion(cuenta_id=self.cuenta.pk, evento_id=evento.pk, clave=uuid4(), **datos)
                return 'ok'
            except ErrorVotacion as error:
                return error.codigo
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            individual = pool.submit(competir, registrar_voto, proyecto_id=otro.pk)
            conjunta = pool.submit(competir, registrar_papeleta, seleccion=seleccion)
            self.assertCountEqual([individual.result(), conjunta.result()], ['ok', 'ALREADY_VOTED'])

        votos = dict(Voto.objects.values_list('evento_id', 'proyecto_id'))
        esperado = {evento.pk: otro.pk} if individual.result() == 'ok' else {
            self.eventos[categoria].pk: proyecto for categoria, proyecto in seleccion.items()
        }
        self.assertEqual(votos, esperado)

    def test_dos_envios_simultaneos_solo_registran_dos_votos(self):
        barrera = Barrier(2)
        def enviar(clave):
            try:
                barrera.wait(timeout=10)
                registrar_papeleta(cuenta_id=self.cuenta.pk,evento_id=self.eventos['consultoria'].pk,seleccion={k:p.pk for k,p in self.proyectos.items()},clave=clave)
                return 'ok'
            except ErrorVotacion as error:return error.codigo
            finally:connections.close_all()
        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados=list(pool.map(enviar,[uuid4(),uuid4()]))
        self.assertCountEqual(resultados,['ok','ALREADY_VOTED'])
        self.assertEqual(Voto.objects.count(),2)
