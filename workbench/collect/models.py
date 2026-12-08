from django.db import models


class SigaaCourse(models.Model):
    institution = models.SlugField()
    sigaa_id = models.CharField(max_length=20)
    name = models.CharField(max_length=200)
    detail = models.CharField(max_length=200, blank=True)
    discovered_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "curso no SIGAA"
        verbose_name_plural = "cursos no SIGAA"
        unique_together = [("institution", "sigaa_id")]
        ordering = ["name"]

    def __str__(self):
        return f"{self.institution.upper()} · {self.name} ({self.detail})"


class SigaaCurriculum(models.Model):
    course = models.ForeignKey(SigaaCourse, on_delete=models.CASCADE, related_name="curricula")
    code = models.CharField(max_length=20)

    class Meta:
        verbose_name = "estrutura no SIGAA"
        verbose_name_plural = "estruturas no SIGAA"
        unique_together = [("course", "code")]

    def __str__(self):
        return f"{self.course} {self.code}"


class Collection(models.Model):
    curriculum = models.ForeignKey(SigaaCurriculum, on_delete=models.CASCADE, related_name="collections")
    created_at = models.DateTimeField(auto_now_add=True)
    ok = models.BooleanField(default=False)
    file = models.CharField(max_length=300, blank=True)
    components = models.PositiveIntegerField(default=0)
    log = models.TextField(blank=True)

    class Meta:
        verbose_name = "coleta"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.curriculum} · {self.created_at:%d/%m %H:%M}"
