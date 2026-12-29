from django.db import migrations

PROVINCIAS_MUNICIPIOS = {
    "Pinar del Río": ["Pinar del Río","Consolación del Sur","Guane","La Palma","Los Palacios","Mantua","Minas de Matahambre","San Juan y Martínez","San Luis","Sandino","Viñales"],
    "Artemisa": ["Artemisa","Alquízar","Bauta","Caimito","Guanajay","Güira de Melena","Mariel","San Antonio de los Baños","Bahía Honda","Candelaria","San Cristóbal"],
    "La Habana": ["Centro Habana","Plaza","Playa","Arroyo Naranjo","Boyeros","Cerro","Cotorro","Diez de Octubre","Guanabacoa","Habana del Este","Habana Vieja","La Lisa","Marianao","Regla","San Miguel del Padrón"],
    "Mayabeque": ["San José de las Lajas","Batabanó","Bejucal","Güines","Jaruco","Madruga","Melena del Sur","Nueva Paz","Quivicán","San Nicolás","Santa Cruz del Norte"],
    "Matanzas": ["Matanzas","Calimete","Cárdenas","Ciénaga de Zapata","Colón","Jagüey Grande","Jovellanos","Limonar","Los Arabos","Martí","Pedro Betancourt","Perico","Unión de Reyes"],
    "Cienfuegos": ["Cienfuegos","Abreus","Aguada de Pasajeros","Cruces","Cumanayagua","Palmira","Rodas","Santa Isabel de las Lajas"],
    "Villa Clara": ["Santa Clara","Caibarién","Camajuaní","Cifuentes","Corralillo","Encrucijada","Manicaragua","Placetas","Quemado de Güines","Ranchuelo","Remedios","Sagua la Grande","Santo Domingo"],
    "Sancti Spíritus": ["Sancti Spíritus","Cabaiguán","Fomento","Jatibonico","La Sierpe","Taguasco","Trinidad","Yaguajay"],
    "Ciego de Ávila": ["Ciego de Ávila","Ciro Redondo","Baraguá","Bolivia","Chambas","Florencia","Majagua","Morón","Primero de Enero","Venezuela"],
    "Camagüey": ["Camagüey","Carlos Manuel de Céspedes","Esmeralda","Florida","Guáimaro","Jimaguayú","Minas","Najasa","Nuevitas","Santa Cruz del Sur","Sibanicú","Sierra de Cubitas","Vertientes"],
    "Las Tunas": ["Las Tunas","Amancio","Colombia","Jesús Menéndez","Jobabo","Majibacoa","Manatí","Puerto Padre"],
    "Holguín": ["Holguín","Antilla","Báguanos","Banes","Cacocum","Calixto García","Cueto","Frank País","Gibara","Mayarí","Moa","Rafael Freyre","Sagua de Tánamo","Urbano Noris"],
    "Granma": ["Bayamo","Bartolomé Masó","Buey Arriba","Campechuela","Cauto Cristo","Guisa","Jiguaní","Manzanillo","Media Luna","Niquero","Pilón","Río Cauto","Yara"],
    "Santiago de Cuba": ["Santiago de Cuba","Contramaestre","Guamá","Julio Antonio Mella","Palma Soriano","San Luis","Segundo Frente","Songo La Maya","Tercer Frente"],
    "Guantánamo": ["Guantánamo","Baracoa","Caimanera","El Salvador","Imías","Maisí","Manuel Tames","Niceto Pérez","San Antonio del Sur","Yateras"],
    "Isla de la Juventud": ["Isla de la Juventud"],
}


def seed_provincias_municipios(apps, schema_editor):
    Province = apps.get_model("core", "Province")
    Municipality = apps.get_model("core", "Municipality")
    for nombre_provincia, municipios in PROVINCIAS_MUNICIPIOS.items():
        provincia, _ = Province.objects.get_or_create(name=nombre_provincia)
        for nombre_municipio in municipios:
            Municipality.objects.get_or_create(province=provincia, name=nombre_municipio)


def eliminar_provincias_municipios(apps, schema_editor):
    Province = apps.get_model("core", "Province")
    Province.objects.filter(name__in=PROVINCIAS_MUNICIPIOS.keys()).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0007_remove_historicalinternationaltopup_base_amount_and_more"),  # ajusta este número si tu makemigrations le puso otra migración como dependencia
    ]

    operations = [
        migrations.RunPython(seed_provincias_municipios, eliminar_provincias_municipios),
    ]