from django.db import models


class Institution(models.Model):
    slug = models.SlugField(unique=True)
    acronym = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20)
    organization = models.CharField(max_length=30)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)

    class Meta:
        verbose_name = "instituição"
        verbose_name_plural = "instituições"
        ordering = ["acronym"]

    def __str__(self):
        return self.acronym


class Campus(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="campuses")
    slug = models.SlugField()
    name = models.CharField(max_length=200)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    country = models.CharField(max_length=2)

    class Meta:
        verbose_name_plural = "campi"
        unique_together = [("institution", "slug")]

    def __str__(self):
        return f"{self.institution} · {self.name}"


class Component(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="components")
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    workload_hours = models.PositiveIntegerField()
    kind = models.CharField(max_length=20)
    activity_type = models.CharField(max_length=20, blank=True)

    class Meta:
        verbose_name = "cadeira"
        unique_together = [("institution", "code")]
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class Equivalence(models.Model):
    component = models.ForeignKey(Component, on_delete=models.CASCADE, related_name="equivalences")
    alternative = models.PositiveIntegerField()
    code = models.CharField(max_length=20)

    class Meta:
        verbose_name = "equivalência"


class Course(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE, related_name="courses")
    campus = models.ForeignKey(Campus, on_delete=models.CASCADE, related_name="courses")
    slug = models.SlugField()
    name = models.CharField(max_length=200)
    degree = models.CharField(max_length=20)
    modality = models.CharField(max_length=20)
    shift = models.CharField(max_length=20)

    class Meta:
        verbose_name = "curso"
        unique_together = [("institution", "slug")]
        ordering = ["name"]

    def __str__(self):
        return f"{self.institution} · {self.name}"


class Curriculum(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="curricula")
    code = models.CharField(max_length=20)
    current = models.BooleanField()
    total_min_hours = models.PositiveIntegerField()
    mandatory_hours = models.PositiveIntegerField()
    elective_min_hours = models.PositiveIntegerField()
    activity_hours = models.PositiveIntegerField()
    min_hours_per_term = models.PositiveIntegerField(null=True, blank=True)
    max_hours_per_term = models.PositiveIntegerField(null=True, blank=True)
    min_semesters = models.PositiveIntegerField()
    standard_semesters = models.PositiveIntegerField()
    max_semesters = models.PositiveIntegerField()

    class Meta:
        verbose_name = "estrutura curricular"
        verbose_name_plural = "estruturas curriculares"
        unique_together = [("course", "code")]

    def __str__(self):
        return f"{self.course} {self.code}"

    @property
    def hours_close(self):
        return self.mandatory_hours + self.elective_min_hours + self.activity_hours == self.total_min_hours


class CurriculumComponent(models.Model):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="items")
    component = models.ForeignKey(Component, on_delete=models.CASCADE, related_name="curriculum_items")
    nature = models.CharField(max_length=20)
    suggested_term = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        verbose_name = "item da matriz"
        verbose_name_plural = "itens da matriz"
        unique_together = [("curriculum", "component")]
        ordering = ["suggested_term", "component__code"]

    def __str__(self):
        return str(self.component)


class Prerequisite(models.Model):
    item = models.ForeignKey(CurriculumComponent, on_delete=models.CASCADE, related_name="prerequisites")
    required = models.ForeignKey(Component, on_delete=models.CASCADE, related_name="required_by")

    class Meta:
        verbose_name = "pré-requisito"


class Source(models.Model):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="sources")
    scope = models.CharField(max_length=20)
    description = models.CharField(max_length=300)
    url = models.URLField(max_length=500, blank=True)
    collected_at = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = "fonte"


class Track(models.Model):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="tracks")
    slug = models.SlugField()
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    components = models.ManyToManyField(Component, related_name="tracks")

    class Meta:
        verbose_name = "trilha (curadoria)"
        verbose_name_plural = "trilhas (curadoria)"

    def __str__(self):
        return self.name
