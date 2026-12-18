from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Bateau(models.Model):
    proprietaire = models.ForeignKey(  settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bateaux", )
    name = models.CharField(max_length=120)
    registration_number = models.CharField(max_length=60, unique=True)
    moteur_type = models.CharField(max_length=120, blank=True)
    capacity_reservoir = models.DecimalField(  max_digits=8, decimal_places=2, default=Decimal("0.00") )
    heures_moteur_totales = models.DecimalField(  max_digits=10, decimal_places=2, default=Decimal("0.00") )
    pourcentage_part_equipage = models.DecimalField( max_digits=5, decimal_places=2, default=Decimal("50.00"), help_text="Part revenant à l'équipage après déduction des charges (%)",)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.registration_number})"


class Excursion(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "En cours"
        CLOSED = "closed", "Terminée"

    bateau = models.ForeignKey( Bateau, on_delete=models.CASCADE, related_name="excursions" )
    depart_at = models.DateTimeField(default=timezone.now)
    return_at = models.DateTimeField(null=True, blank=True)
    zone_label = models.CharField(max_length=120, blank=True)
    effectif_equipage = models.PositiveSmallIntegerField(default=1)
    heures_moteur = models.DecimalField( max_digits=7, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField( max_length=10, choices=Status.choices, default=Status.OPEN )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-depart_at"]

    def __str__(self):
        return f"Sortie #{self.pk} - {self.bateau.name}"

    @property
    def total_depenses(self) -> Decimal:
        agg = self.depenses.aggregate(total=models.Sum("total_montant"))
        return agg["total"] or Decimal("0.000")

    @property
    def total_fuel_liters(self) -> Decimal:
        agg = self.depenses.filter(category=DepenseMaree.Category.FUEL).aggregate(
            total=models.Sum("quantity")
        )
        return agg["total"] or Decimal("0.00")

    @property
    def total_revenue(self) -> Decimal:
        agg = self.catches.aggregate(total=models.Sum("total_montant"))
        return agg["total"] or Decimal("0.000")

    @property
    def net_benefice(self) -> Decimal:
        return self.total_revenue - self.total_depenses

    @property
    def reserve_equipage(self) -> Decimal:
        if self.net_benefice <= 0:
            return Decimal("0.000")
        return (
            (self.net_benefice * self.bateau.pourcentage_part_equipage)
            / Decimal("100.00")
        ).quantize(Decimal("0.001"))

    @property
    def par_part_equipage(self) -> Decimal:
        if self.effectif_equipage <= 0:
            return Decimal("0.000")
        return (self.reserve_equipage / Decimal(self.effectif_equipage)).quantize(
            Decimal("0.001")
        )


class DepenseMaree(models.Model):
    class Category(models.TextChoices):
        FUEL = "fuel", "Carburant"
        ICE = "ice", "Glace"
        BAIT = "bait", "Appâts"
        FOOD = "food", "Vivres"
        PORT = "port", "Droits de port"
        GEAR = "gear", "Matériel / Filets"
        OTHER = "other", "Autre"

    excursion = models.ForeignKey( Excursion, on_delete=models.CASCADE, related_name="depenses")
    category = models.CharField(max_length=16, choices=Category.choices)
    quantity = models.DecimalField( max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],)
    unit = models.CharField(max_length=24, default="L")
    unit_price = models.DecimalField( max_digits=10,  decimal_places=3, validators=[MinValueValidator(Decimal("0.000"))], )
    total_montant = models.DecimalField(max_digits=12, decimal_places=3, editable=False)
    recu_photo = models.ImageField(upload_to="receipts/%Y/%m/", blank=True, null=True)
    recorded_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.get_category_display()} - {self.total_montant}"

    def save(self, *args, **kwargs):
        self.total_montant = (self.quantity * self.unit_price).quantize(Decimal("0.001"))
        super().save(*args, **kwargs)


class Capture(models.Model):
    excursion = models.ForeignKey( Excursion, on_delete=models.CASCADE, related_name="catches" )
    espece = models.CharField(max_length=100)
    poids_kg = models.DecimalField( max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],)
    prix_per_kg = models.DecimalField( max_digits=10,  decimal_places=3,  validators=[MinValueValidator(Decimal("0.000"))], )
    total_montant = models.DecimalField(max_digits=12, decimal_places=3, editable=False)

    def __str__(self):
        return f"{self.espece} ({self.poids_kg} kg)"

    def save(self, *args, **kwargs):
        self.total_montant = (self.poids_kg * self.prix_per_kg).quantize(Decimal("0.001"))
        super().save(*args, **kwargs)


class MaintenanceLog(models.Model):
    excursion = models.ForeignKey( Excursion, on_delete=models.SET_NULL,  null=True,   blank=True,  related_name="maintenances", )
    bateau = models.ForeignKey(  Bateau, on_delete=models.CASCADE, related_name="maintenances" )
    action = models.CharField(max_length=120)
    depenses = models.DecimalField( max_digits=12, decimal_places=3, default=Decimal("0.000") )
    heure_moteur_revision = models.DecimalField(max_digits=10, decimal_places=2)
    prochaine_revision = models.DecimalField(        max_digits=10, decimal_places=2, null=True, blank=True    )
    performed_at = models.DateField(default=timezone.localdate)

    def __str__(self):
        return f"{self.bateau.name} - {self.action}"