from django.core.management.base import BaseCommand, CommandError

from eagle_import.services import import_eagle_exports


class Command(BaseCommand):
    help = "Reimporta los archivos Eagle asociados a un ImportProject."

    def add_arguments(self, parser):
        parser.add_argument("project_id", type=int)

    def handle(self, *args, **options):
        project_id = options["project_id"]
        try:
            project = import_eagle_exports(project_id)
        except Exception as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(f"Proyecto importado: {project.name}"))
        if project.warnings:
            self.stdout.write(self.style.WARNING(project.warnings))
