import unicodedata

from core.models import BeneficiaryPhone

# Datos del beneficiario que cada operación necesita, con su nombre para los avisos
FIELD_LABELS = {
    "phone_number": "teléfono",
    "province": "provincia",
    "municipality": "municipio",
    "address": "dirección",
    "card_number": "número de tarjeta",
    "wallet_network": "red de wallet",
    "wallet_address": "dirección de wallet",
}

# Para cada operación: dato del beneficiario -> campo del formulario donde se escribe si falta
OPERATION_DATA_FIELDS = {
    "recarga": {"phone_number": "phone_number"},
    "recarga_internacional": {"phone_number": "phone_number"},
    "remesa_efectivo": {
        "province": "beneficiary_province",
        "municipality": "beneficiary_municipality",
        "address": "beneficiary_address",
    },
    "remesa_transferencia": {
        "card_number": "card_number",
        "wallet_network": "wallet_network",
        "wallet_address": "wallet_address",
    },
}


def required_fields(op_type, destination_type=None):
    """Datos que el beneficiario debe tener para esta operación."""
    if op_type in ("recarga", "recarga_internacional"):
        return ["phone_number"]
    if op_type == "remesa_efectivo":
        return ["province", "municipality", "address"]
    if op_type == "remesa_transferencia":
        return ["wallet_network", "wallet_address"] if destination_type == "wallet" else ["card_number"]
    return []


def normalize_name(text):
    """Para comparar nombres sin importar mayúsculas, tildes ni espacios de más."""
    text = unicodedata.normalize("NFD", text or "")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(text.split()).lower()


def beneficiary_label(b):
    """El nombre con el que sale en la lista (nombre y apellido)."""
    full = f"{b.name} {b.last_name}".strip()
    return full or b.phone_number or b.card_number or b.wallet_address or f"Beneficiario {b.pk}"


def has_value(b, field):
    if field in ("province", "municipality"):
        return getattr(b, f"{field}_id") is not None
    return bool((getattr(b, field) or "").strip())


def find_beneficiary(client, text, beneficiary_id=None):
    """El beneficiario de este cliente que se llama como el texto, o None si es un nombre nuevo."""
    wanted = normalize_name(text)
    if client is None or not wanted:
        return None
    candidates = list(BeneficiaryPhone.objects.filter(client=client))
    if beneficiary_id and str(beneficiary_id).isdigit():
        for b in candidates:
            if b.pk == int(beneficiary_id) and normalize_name(beneficiary_label(b)) == wanted:
                return b
    for b in candidates:
        if normalize_name(beneficiary_label(b)) == wanted:
            return b
    return None


def duplicate_name_exists(client, name, last_name="", exclude_pk=None):
    """¿Ya hay otro beneficiario de este cliente con el mismo nombre?"""
    wanted = normalize_name(f"{name} {last_name}")
    if not wanted:
        return False
    qs = BeneficiaryPhone.objects.filter(client=client)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return any(normalize_name(f"{b.name} {b.last_name}") == wanted for b in qs)


def beneficiary_to_dict(b):
    return {
        "id": b.pk,
        "label": beneficiary_label(b),
        "phone_number": b.phone_number,
        "card_number": b.card_number,
        "wallet_network": b.wallet_network,
        "wallet_address": b.wallet_address,
        "address": b.address,
        "province": b.province_id,
        "municipality": b.municipality_id,
    }


def save_beneficiary(client, typed_name, existing, new_data):
    """
    Deja el beneficiario guardado en la lista del cliente: si ya existía, le asigna solo los datos
    que le faltaban; si es nuevo, lo crea con el nombre escrito y esos datos.
    """
    if existing is not None and existing.client_id == client.pk:
        beneficiary = existing
        for field, value in new_data.items():
            if not has_value(beneficiary, field):
                setattr(beneficiary, field, value)
        beneficiary.save()
        return beneficiary
    found = find_beneficiary(client, typed_name)
    if found is not None:
        return save_beneficiary(client, typed_name, found, new_data)
    return BeneficiaryPhone.objects.create(client=client, name=typed_name.strip(), **new_data)