from pathlib import Path

models_path = Path("/opt/workflow/django/core/models.py")

text = models_path.read_text()

if "class EmailQueue" in text:
    print("EmailQueue model already exists.")
    raise SystemExit()

model_code = """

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
"""

text += model_code

models_path.write_text(text)

print("Patched:", models_path)
