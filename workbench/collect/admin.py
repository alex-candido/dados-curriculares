from pathlib import Path

from django.conf import settings
from django.contrib import admin, messages
from django.core.management import call_command
from django.utils.html import format_html, format_html_join

from catalog.admin import InstitutionAdmin
from catalog.models import Institution

from . import export
from .models import Collection, SigaaCourse, SigaaCurriculum
from .sigaa import sigaa


def discover_courses(modeladmin, request, queryset):
    for inst in queryset:
        sigaa.use(inst.slug)
        found = sigaa.list_courses()
        for c in found:
            SigaaCourse.objects.update_or_create(institution=inst.slug, sigaa_id=c["id"],
                                                 defaults={"name": c["name"], "detail": c["detail"]})
        messages.success(request, f"{inst}: {len(found)} cursos encontrados no SIGAA")


discover_courses.short_description = "Descobrir cursos no SIGAA"
InstitutionAdmin.actions = [discover_courses]
admin.site.unregister(Institution)
admin.site.register(Institution, InstitutionAdmin)


class CurriculumInline(admin.TabularInline):
    model = SigaaCurriculum
    extra = 0
    show_change_link = True


@admin.register(SigaaCourse)
class SigaaCourseAdmin(admin.ModelAdmin):
    list_display = ["name", "detail", "sigaa_id", "institution"]
    list_filter = ["institution"]
    search_fields = ["name", "detail"]
    inlines = [CurriculumInline]
    actions = ["list_curricula"]

    @admin.action(description="Listar as estruturas curriculares")
    def list_curricula(self, request, queryset):
        for course in queryset:
            sigaa.use(course.institution)
            codes = sigaa.list_curricula(course.sigaa_id)
            for code in codes:
                SigaaCurriculum.objects.get_or_create(course=course, code=code)
            messages.success(request, f"{course.name}: {', '.join(codes) or 'nenhuma estrutura'}")


class CollectionInline(admin.TabularInline):
    model = Collection
    fields = ["created_at", "ok", "components", "file"]
    readonly_fields = fields
    extra = 0
    show_change_link = True


@admin.register(SigaaCurriculum)
class SigaaCurriculumAdmin(admin.ModelAdmin):
    list_display = ["course", "code"]
    list_filter = ["course__institution"]
    search_fields = ["course__name", "code"]
    inlines = [CollectionInline]
    actions = ["download_report"]

    @admin.action(description="Baixar o relatório da estrutura")
    def download_report(self, request, queryset):
        for cur in queryset:
            course = cur.course
            out = settings.CACHE_DIR / course.institution / f"{course.sigaa_id}-{cur.code.replace('/', '-')}.md"
            out.parent.mkdir(parents=True, exist_ok=True)
            run = Collection(curriculum=cur, file=str(out.relative_to(settings.REPO_DIR)))
            try:
                sigaa.use(course.institution)
                run.components = sigaa.report(course.sigaa_id, cur.code, str(out))
                run.ok = True
                messages.success(request, f"{cur}: {run.components} cadeiras")
            except (Exception, SystemExit) as error:
                run.log = repr(error)
                messages.error(request, f"{cur}: falhou ({error})")
            run.save()


def review(run):
    course = run.curriculum.course
    path = settings.REPO_DIR / run.file
    codes = sorted(course.curricula.values_list("code", flat=True))
    sigaa.use(course.institution)
    return export.build(settings.REPO_DIR, course.institution, export.read_header(path.read_text(encoding="utf-8")),
                        sigaa.parse(path), f"{sigaa.BASE}curriculo.jsf?lc=pt_BR&id={course.sigaa_id}",
                        f"{run.created_at:%Y-%m-%d}", current=run.curriculum.code == codes[-1])


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ["curriculum", "created_at", "ok", "components"]
    list_filter = ["ok", "curriculum__course__institution"]
    readonly_fields = ["curriculum", "created_at", "ok", "file", "components", "log", "revision", "collected"]
    actions = ["export_to_data"]

    @admin.display(description="revisão")
    def revision(self, run):
        if not run.ok:
            return "—"
        r = review(run)
        cur = r["curriculum"]
        lines = [("curso", f"{r['slug']} (campus {r['campus'] or '?'})"),
                 ("estrutura", f"{cur['code']}, atual: {cur['current']}"),
                 ("horas", f"{cur['total_min_hours']} = {cur['mandatory_hours']} obrigatórias + "
                           f"{cur['elective_min_hours']} optativas + {cur['activity_hours']} atividades"),
                 ("cadeiras novas no catálogo", len(r["new_components"]))]
        lines += [("✖ impede a exportação", e) for e in r["errors"]]
        lines += [("⚠ atenção", w) for w in r["warnings"]]
        return format_html("<table>{}</table>", format_html_join("", "<tr><th>{}</th><td>{}</td></tr>", lines))

    @admin.action(description="Exportar para data/")
    def export_to_data(self, request, queryset):
        done = 0
        for run in queryset.filter(ok=True):
            r = review(run)
            if r["errors"]:
                messages.error(request, f"{run.curriculum}: {'; '.join(r['errors'])}")
                continue
            export.write(settings.REPO_DIR, run.curriculum.course.institution, r)
            done += 1
            messages.success(request, f"{run.curriculum}: gravado em data/{run.curriculum.course.institution}/courses/"
                                      f"{r['slug']}/{r['curriculum']['code']}/ ({len(r['new_components'])} cadeiras novas)")
        if done:
            call_command("load_data")

    @admin.display(description="cadeiras coletadas")
    def collected(self, run):
        path = settings.REPO_DIR / run.file
        if not run.ok or not Path(path).exists():
            return "—"
        items = sigaa.parse(path)
        return format_html_join("", "<div>{} · {} · {}h · {} · {}º</div>",
                                ((c, i["name"], i["hours"], i["nature"], i["term"] or "–") for c, i in items.items()))
