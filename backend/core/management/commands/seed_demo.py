"""Create only fictitious data in a fresh, explicitly enabled local demonstration."""
import os,io
from datetime import timedelta
from uuid import NAMESPACE_URL,uuid5
from django.conf import settings
from django.core.management.base import BaseCommand,CommandError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.contrib.auth.models import Permission
from PIL import Image,ImageDraw
from core.models import Cuenta,PeriodoAcademico,Carrera,Ramo,PerfilAcademico,Voto
from core.modelos_contenidos import Evento,Proyecto,Stand,ImagenProyecto,Noticia,Publicacion,EnlaceProyecto

CODE='PORTFOLIO-DEMO-2026'
def uid(name):return uuid5(NAMESPACE_URL,'proyectoelegidos-portfolio-demo/'+name)
def picture(index):
    output=io.BytesIO();image=Image.new('RGB',(720,440),'#fafafa');draw=ImageDraw.Draw(image)
    colors=['#DA291C','#3D3935','#59636f'];color=colors[index%3]
    draw.rounded_rectangle((65,65,655,375),radius=24,fill=color)
    draw.rectangle((125,125,595,315),outline='white',width=5)
    draw.line((125,315,360,170,595,315),fill='white',width=6)
    image.save(output,format='PNG');return ContentFile(output.getvalue())

class Command(BaseCommand):
    help='Populate only the isolated local demonstration, without importing real people or votes.'
    @transaction.atomic
    def handle(self,*args,**options):
        if not settings.DEBUG or os.environ.get('PORTFOLIO_DEMO')!='1':raise CommandError('Demo requires DEBUG and PORTFOLIO_DEMO=1 in its isolated environment.')
        existing=PeriodoAcademico.objects.filter(codigo=CODE).exists()
        if not existing and (Cuenta.objects.exists() or Evento.objects.exists()):raise CommandError('Refusing to seed an existing non-demo installation.')
        if PeriodoAcademico.objects.exclude(codigo=CODE).exists():raise CommandError('Refusing to change a different academic dataset.')
        required=('DEMO_ADMIN_PASSWORD','DEMO_STUDENT_PASSWORD','DEMO_CLIENT_PASSWORD','DEMO_ENTREPRENEUR_PASSWORD')
        if any(len(os.environ.get(key,''))<20 for key in required):raise CommandError('Generate independent local credentials with scripts/init_env.py.')
        now=timezone.now().replace(microsecond=0)
        period,_=PeriodoAcademico.objects.get_or_create(id=uid('period'),defaults={'codigo':CODE,'nombre':'Período académico de demostración','esta_activo':True})
        career,_=Carrera.objects.get_or_create(id=uid('career'),defaults={'codigo':'DEMO-ICI','nombre':'Ingeniería Civil Informática','esta_activa':True})
        course_names=['Consultoría Informática','Especialidad 03','Fundamentos de IoT','Desarrollo Web','Base de Datos']
        courses=[]
        for index,name in enumerate(course_names):
            course,_=Ramo.objects.get_or_create(id=uid('course-'+str(index)),defaults={'codigo':'DEMO-'+str(index+1),'nombre':name,'carrera':career,'periodo_academico':period,'esta_activo':True});courses.append(course)
        emails=[os.environ.get('DEMO_ADMIN_EMAIL','admin@portfolio.example.test'),os.environ.get('DEMO_STUDENT_EMAIL','estudiante@campus.example.test'),'cliente@portfolio.example.test','emprendedor@portfolio.example.test']
        if any(not address.endswith('.test') for address in emails):raise CommandError('Demo accounts must use reserved .test addresses.')
        people=[]
        for index,(email,key,role,name) in enumerate(zip(emails,required,['client','student','client','entrepreneur'],['Administración DEMO','Estudiante DEMO','Cliente DEMO','Emprendedor DEMO'])):
            person=Cuenta.objects.filter(correo=email).first()
            if not person:
                person=Cuenta.objects.create_user(email,os.environ[key],id=uid('person-'+str(index)),nombre_visible=name,rol=role,is_active=True,validado=True,is_staff=index in (0,3),is_superuser=index==0,es_auditor=index==0)
            people.append(person)
        admin,student,client,entrepreneur=people
        entrepreneur.user_permissions.add(*Permission.objects.filter(content_type__app_label='core',codename__in=['view_proyecto','change_proyecto']))
        PerfilAcademico.objects.get_or_create(cuenta=student,periodo_academico=period,defaults={'carrera':career,'ramo':courses[0],'estado':'confirmed','confirmado_en':now})
        titles=['Proyecto de consultoría DEMO','Proyecto de especialidad III DEMO','Feria IoT DEMO','Muestra académica finalizada DEMO','Muestra académica próxima DEMO','Borrador de convocatoria DEMO']
        events=[];projects=[]
        for index,title in enumerate(titles):
            opens=now-timedelta(days=1);closes=now+timedelta(days=7)
            if index==3:opens=now-timedelta(days=7);closes=now-timedelta(days=1)
            elif index==4:opens=now+timedelta(days=2);closes=now+timedelta(days=9)
            event,_=Evento.objects.get_or_create(id=uid('event-'+str(index)),defaults={'periodo_academico':period,'titulo':title,'descripcion':'Convocatoria ficticia para explorar el sistema completo. No representa una actividad real.','lugar':'Campus de demostración · Sala académica','estado_publicacion':'draft' if index==5 else 'published','votacion_abre':opens,'votacion_cierra':closes,'zona_horaria':'America/Santiago','public_vote':index==0,'resultados_publicados':index==3})
            event.administradores_resultados.add(admin);events.append(event)
            for number in range(3 if index<3 else 2 if index<5 else 1):
                key=f'{index}-{number}'
                project,_=Proyecto.objects.get_or_create(id=uid('project-'+key),defaults={'evento':event,'editor':entrepreneur if index==5 else None,'carrera':career,'ramo':courses[min(index,4)],'titulo':f'Proyecto demostrativo {index+1}.{number+1}','resumen':'Solución académica ficticia para practicar presentación, galería, stands y votación.','descripcion':'Este proyecto, sus integrantes y los votos de ejemplo son completamente ficticios. La aplicación y sus reglas de negocio son las implementadas por el equipo original.','integrantes_publicos':f'Participante DEMO {index+1}{number+1}A\nParticipante DEMO {index+1}{number+1}B','estado_publicacion':'draft' if index==5 else 'published','es_elegible':index!=5})
                projects.append(project)
                Stand.objects.get_or_create(proyecto=project,defaults={'nombre':f'Stand DEMO {index+1}{number+1}','ubicacion':'Sector académico de demostración','presentacion_inicio':opens,'presentacion_fin':closes})
                if not project.imagenes.exists():
                    image=ImagenProyecto(proyecto=project,texto_alternativo='Ilustración geométrica de demostración',posicion=0,autorizada=True)
                    image.imagen.save('demo-'+key+'.png',picture(index+number),save=True)
                EnlaceProyecto.objects.get_or_create(proyecto=project,etiqueta='Información de demostración',defaults={'url':'https://example.test/demostracion','tipo':'demo','autorizado':True})
            Noticia.objects.get_or_create(id=uid('news-'+str(index)),defaults={'evento':event,'titulo':'Información ficticia de la muestra','cuerpo':'Noticias de demostración sin datos personales ni enlaces externos operativos.','estado_publicacion':'draft' if index==5 else 'published','publicada_en':now})
        for index,person in enumerate((client,entrepreneur)):
            project=Proyecto.objects.get(id=uid('project-3-'+str(index)))
            Voto.objects.get_or_create(evento=events[3],cuenta=person,defaults={'proyecto':project,'clave_idempotencia':uid('historical-vote-'+str(index)),'tipo_votante':person.rol,'registrado_en':events[3].votacion_abre+timedelta(hours=1)})
        self.stdout.write(f'Demo ready: {Evento.objects.count()} events, {Proyecto.objects.count()} projects, {Cuenta.objects.count()} fictitious accounts. No passwords printed. Existing demo data was preserved.')
