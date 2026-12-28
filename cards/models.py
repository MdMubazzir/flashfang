from django.db import models
from django.utils import timezone


class Notebook(models.Model):
    name = models.CharField(max_length=120, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Subject(models.Model):
    notebook = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name="subjects")
    name = models.CharField(max_length=120)
<<<<<<< HEAD
    notes = models.TextField(blank=True, default="")
=======
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["notebook", "name"], name="uniq_subject_per_notebook")
        ]

    def __str__(self):
        return f"{self.notebook} / {self.name}"


class Flashcard(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="cards")
    front = models.TextField()
    back = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    # Spaced-repetition state (a card with due=None has never been reviewed = "new")
    ease = models.FloatField(default=2.5)
    interval = models.PositiveIntegerField(default=0)   # days
    reps = models.PositiveIntegerField(default=0)       # successful reviews in a row
    lapses = models.PositiveIntegerField(default=0)     # times forgotten
    due = models.DateField(null=True, blank=True, db_index=True)
    first_reviewed = models.DateField(null=True, blank=True, db_index=True)
    last_reviewed = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.front[:60]

    @property
    def is_new(self):
        return self.due is None


class ReviewLog(models.Model):
    card = models.ForeignKey(Flashcard, on_delete=models.CASCADE, related_name="logs")
    known = models.BooleanField()
    reviewed_at = models.DateTimeField(default=timezone.now)
    client_id = models.CharField(max_length=64, unique=True)  # makes offline sync idempotent

    class Meta:
        ordering = ["-reviewed_at"]
