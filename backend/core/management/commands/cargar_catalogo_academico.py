from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from core.catalogo_academico import RUTA_CATALOGO, cargar_catalogo, leer_catalogo


class Command(BaseCommand):
    help = "Carga un catálogo académico manual con fuentes oficiales, sin reemplazar datos existentes."

    def add_arguments(self, parser):
        parser.add_argument("--periodo", required=True, help="Código del período académico del evento.")
        parser.add_argument(
            "--nombre-periodo",
            help="Nombre para crear un período inexistente; no renombra uno existente.",
        )
        parser.add_argument("--archivo", default=str(RUTA_CATALOGO), help="JSON local de datos y procedencia.")
        parser.add_argument(
            "--simular", action="store_true",
            help="Valida y muestra las altas previstas sin escribir en la base.",
        )

    def handle(self, *args, **options):
        try:
            catalogo = leer_catalogo(options["archivo"])
            cobertura = catalogo["coverage"]
            self.stdout.write(f"Carrera: {catalogo['career']['name']} ({catalogo['career']['code']})")
            self.stdout.write(f"Cobertura: {cobertura['campus']}; {cobertura['study_mode']}.")
            self.stdout.write(f"Plan de referencia: {cobertura['plan_reference']}")
            self.stdout.write(f"Destino: {connection.vendor}; base {connection.settings_dict['NAME']}")
            self.stdout.write(cobertura["selection_notice"])
            resultado = cargar_catalogo(
                catalogo,
                options["periodo"],
                options["nombre_periodo"],
                simular=options["simular"],
            )
        except (OSError, ValueError) as error:
            raise CommandError(str(error)) from error

        self.stdout.write("SIMULACIÓN: sin escrituras." if options["simular"] else "Carga completada.")
        self.stdout.write(f"Período {resultado['periodo']}: {'nuevo' if resultado['periodo_creado'] else 'existente'}.")
        nuevas = int(resultado["carrera_creada"])
        self.stdout.write(f"Carreras: {nuevas} nuevas, {1 - nuevas} existentes.")
        self.stdout.write(f"Ramos: {resultado['ramos_nuevos']} nuevos, {resultado['ramos_existentes']} existentes.")
        self.stdout.write("Se conservan los UUID, los estados activos/inactivos y las relaciones existentes.")
