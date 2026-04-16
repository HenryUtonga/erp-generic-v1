from django.db import models

# Create your models here.


class EmailQueue(models.Model):
    subject = models.CharField(max_length=500)
    body = models.TextField()
    recipients = models.TextField(help_text="Comma separated email addresses")

    status = models.CharField(
        max_length=20,
        choices=[
            ("PENDING", "Pending"),
            ("SENT", "Sent"),
            ("FAILED", "Failed"),
        ],
        default="PENDING",
    )

    attempts = models.IntegerField(default=0)
    last_error = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.subject} -> {self.recipients}"
