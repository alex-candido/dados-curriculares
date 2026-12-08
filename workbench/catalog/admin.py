from django.contrib import admin

from . import models as m


class CampusInline(admin.TabularInline):
    model = m.Campus
    extra = 0


class CourseInline(admin.TabularInline):
    model = m.Course
    fields = ["name", "campus", "degree", "modality", "shift"]
    extra = 0
    show_change_link = True


@admin.register(m.Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = ["acronym", "name", "category", "city", "state"]
    inlines = [CampusInline, CourseInline]


class CurriculumInline(admin.TabularInline):
    model = m.Curriculum
    fields = ["code", "current", "total_min_hours"]
    extra = 0
    show_change_link = True


@admin.register(m.Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["name", "institution", "campus", "degree", "shift"]
    list_filter = ["institution", "degree"]
    search_fields = ["name"]
    inlines = [CurriculumInline]


class ItemInline(admin.TabularInline):
    model = m.CurriculumComponent
    fields = ["component", "nature", "suggested_term", "requires"]
    readonly_fields = ["requires"]
    autocomplete_fields = ["component"]
    extra = 0

    @admin.display(description="exige")
    def requires(self, item):
        return ", ".join(p.required.code for p in item.prerequisites.all()) or "—"


class SourceInline(admin.TabularInline):
    model = m.Source
    extra = 0


class TrackInline(admin.TabularInline):
    model = m.Track
    fields = ["name", "description"]
    extra = 0


@admin.register(m.Curriculum)
class CurriculumAdmin(admin.ModelAdmin):
    list_display = ["course", "code", "current", "total_min_hours", "items_count", "hours_check"]
    list_filter = ["current", "course__institution"]
    inlines = [SourceInline, ItemInline, TrackInline]

    @admin.display(description="cadeiras")
    def items_count(self, cur):
        return cur.items.count()

    @admin.display(description="horas fecham", boolean=True)
    def hours_check(self, cur):
        return cur.hours_close


class EquivalenceInline(admin.TabularInline):
    model = m.Equivalence
    extra = 0


@admin.register(m.Component)
class ComponentAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "workload_hours", "kind", "institution"]
    list_filter = ["institution", "kind", "activity_type"]
    search_fields = ["code", "name"]
    inlines = [EquivalenceInline]
