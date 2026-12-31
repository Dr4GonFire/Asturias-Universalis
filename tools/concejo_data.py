"""Hand-curated per-concejo data: demonyms (culture names), 2026 mayors, comarca grouping (trade nodes), name helpers."""
import re, unicodedata

# demonym used as culture name (display) -- Wikilengua, Topónimos de España/Asturias
DEMONYM = {
 "Allande": "Allandés", "Aller": "Allerano", "Amieva": "Amievense", "Avilés": "Avilesino", "Belmonte de Miranda": "Belmontino",
 "Bimenes": "Yerbato", "Boal": "Boalés", "Cabrales": "Cabraliego", "Cabranes": "Cabranés", "Candamo": "Candamino",
 "Cangas del Narcea": "Cangués", "Cangas de Onís": "Cangués", "Caravia": "Caraviense", "Carreño": "Carreñero",
 "Caso": "Casín", "Castrillón": "Castrillonense", "Castropol": "Castropolense", "Coaña": "Coañés", "Colunga": "Colungués",
 "Corvera de Asturias": "Corverano", "Cudillero": "Cudillerense", "Degaña": "Degañés", "El Franco": "Franquino", "Gijón": "Gijonés",
 "Gozón": "Gozoniego", "Grado": "Gradense", "Grandas de Salime": "Grandalés", "Ibias": "Ibiense", "Illano": "Illanés",
 "Illas": "Illano", "Langreo": "Langreano", "Laviana": "Lavianés", "Lena": "Lenense", "Valdés": "Valdesano", "Llanera": "Llanerense",
 "Llanes": "Porruano", "Mieres": "Mierense", "Morcín": "Morciniego", "Muros de Nalón": "Murense", "Nava": "Naveto",
 "Navia": "Naviego", "Noreña": "Noreñense", "Onís": "Onisense", "Oviedo": "Ovetense", "Parres": "Parragueso",
 "Peñamellera Alta": "Peñamellero", "Peñamellera Baja": "Peñamellero", "Pesoz": "Pesocense", "Piloña": "Piloñés",
 "Ponga": "Pongueto", "Pravia": "Praviano", "Proaza": "Proacense", "Quirós": "Quirosano", "Las Regueras": "Reguerano",
 "Ribadedeva": "Riodevano", "Ribadesella": "Riosellano", "Ribera de Arriba": "Riberano", "Riosa": "Riosano", "Salas": "Salense",
 "San Martín del Rey Aurelio": "Aureliano", "San Martín de Oscos": "Sanmartiego", "Santa Eulalia de Oscos": "Santalleno",
 "San Tirso de Abres": "Santirsiago", "Santo Adriano": "Santadrín", "Sariego": "Saregano", "Siero": "Sierense", "Sobrescobio": "Coyano",
 "Somiedo": "Somedano", "Soto del Barco": "Sotriano", "Tapia de Casariego": "Tapiego", "Taramundi": "Taramundés", "Teverga": "Tevergano",
 "Tineo": "Tinetense", "Vegadeo": "Vegadense", "Villanueva de Oscos": "Villanovés", "Villaviciosa": "Villaviciosano",
 "Villayón": "Villayonense", "Yernes y Tameza": "Tamezano",
}

# Eonavian culture group: eastern tech group, seen only by eastern
EONAVIAN = {
 "Allande", "Boal", "Castropol", "Coaña", "El Franco", "Grandas de Salime", "Ibias", "Illano", "Navia", "Pesoz", "San Martín de Oscos", "San Tirso de Abres", "Santa Eulalia de Oscos", "Tapia de Casariego", "Taramundi", "Vegadeo", "Villanueva de Oscos", "Villayón",
}

# mayors in office (elected 28 May 2023). Source: COPE municipal map June 2023 + spot checks (Llanes, Ibias, Lena, Ribadesella)
MAYORS = {}
for line in """Aller: Juan Carlos Iglesias
Avilés: Mariví Monteserín
Belmonte de Miranda: Gilberto Alonso
Boal: José Antonio Barrientos
Cabrales: José Sánchez
Cabranes: Gerardo Fabián
Candamo: Marta Menéndez
Caso: Miguel Ángel Fernández
Corvera de Asturias: Iván Fernández
Cudillero: Carlos Valle
Degaña: Óscar Ancares
El Franco: Cecilia Pérez
Gozón: Jorge Suárez
Grandas de Salime: Eustaquio Revilla
Illano: Iván Rodríguez
Las Regueras: María Isabel Méndez
Laviana: Julio García
Llanera: Gerardo Sanz
Muros de Nalón: Celestino Novo
Nava: Juan Cañal
Onís: José Manuel Abeledo
Parres: Emilio García
Pesoz: Lucía Villanueva
Piloña: Iván Allende
Ponga: Marta Alonso
Pravia: David Alonso
Proaza: Jesús María García
Ribera de Arriba: Tomás Manuel Fernández
Riosa: Roberto Álvarez
San Martín del Rey Aurelio: José Ramón Martín
Santa Eulalia de Oscos: Marcos Niño
Santo Adriano: Elvira Menéndez
San Tirso de Abres: Clemente Martínez
Siero: Ángel García
Sobrescobio: Marcelino Martínez
Somiedo: Belarmino Fernández
Taramundi: César Villabrille
Valdés: Óscar Pérez
Vegadeo: César Álvarez
Villanueva de Oscos: Abel Lastra
Villaviciosa: Alejandro Vega
Yernes y Tameza: María Díaz
Allande: Mariví López
Amieva: Carlos Salazar
Oviedo: Alfredo Canteli
Cangas del Narcea: José Luis Fontaniella
Cangas de Onís: José Manuel González
Caravia: Salomé Sanmartino
Castrillón: Eloy Alonso
Coaña: Rosana González
Ibias: Gemma Álvarez
Navia: Ana Isabel Fernández
Peñamellera Baja: José Manuel Fernández
Ribadesella: Paulo García
San Martín de Oscos: Pedro Álvarez
Tapia de Casariego: Pedro Fernández
Tineo: Montserrat Fernández
Villayón: Montserrat González
Carreño: Ángel García
Grado: José Luis Trabanco
Illas: Alberto Tirador
Langreo: Roberto García
Lena: Gemma Álvarez
Mieres: Aníbal Vázquez
Morcín: Maximino García
Quirós: Rodrigo Suárez
Teverga: Adrián Gayo
Colunga: José Ángel Toyos
Gijón: Carmen Moriyón
Peñamellera Alta: José Antonio Roque
Salas: Sergio Hidalgo
Bimenes: Aitor García
Sariego: Saúl Bastián
Soto del Barco: Jaime Pérez
Castropol: Francisco Javier Vinjoy
Noreña: Amparo Antuña
Ribadedeva: Jorge Martínez
Llanes: Enrique Riestra""".splitlines():
    k, v = line.split(": "); MAYORS[k] = v
COMPOUND = ("José Luis", "José Manuel", "José Antonio", "José Ramón", "José Ángel", "Juan Carlos", "Miguel Ángel", "María Isabel", "Ana Isabel",
            "Jesús María", "Tomás Manuel", "Francisco Javier")
FEMALE = {"Mariví", "Marta", "Cecilia", "María", "Lucía", "Elvira", "Salomé", "Rosana", "Gemma", "Ana", "Montserrat", "Carmen", "Amparo"}
def split_name(full):
    for c in COMPOUND:
        if full.startswith(c + " "): return c, full[len(c) + 1:]
    a, b = full.split(" ", 1); return a, b

COMARCAS = {
 "cuencas_mineras": ("Cuencas Mineras", 37, ["Aller", "Langreo", "Laviana", "Lena", "Mieres", "Morcín", "Riosa", "San Martín del Rey Aurelio", "Sobrescobio", "Caso", "Bimenes"]),
 "centro": ("Centro", 44, ["Oviedo", "Siero", "Noreña", "Llanera", "Las Regueras", "Ribera de Arriba", "Grado", "Proaza", "Santo Adriano", "Yernes y Tameza", "Quirós", "Teverga",
                           "Avilés", "Castrillón", "Corvera de Asturias", "Gozón", "Illas", "Soto del Barco", "Muros de Nalón", "Pravia", "Candamo"]),
 "oriente": ("Oriente", 12, ["Cangas de Onís", "Onís", "Cabrales", "Peñamellera Alta", "Peñamellera Baja", "Ribadedeva", "Llanes", "Ribadesella", "Parres", "Piloña", "Amieva",
                             "Ponga", "Colunga", "Caravia", "Villaviciosa", "Cabranes", "Nava", "Sariego"]),
 "occidente": ("Occidente", 73, ["Allande", "Belmonte de Miranda", "Boal", "Cangas del Narcea", "Castropol", "Coaña", "Cudillero", "Degaña", "El Franco", "Grandas de Salime", "Ibias",
                                 "Illano", "Navia", "Pesoz", "Salas", "San Martín de Oscos", "San Tirso de Abres", "Santa Eulalia de Oscos", "Somiedo", "Tapia de Casariego", "Taramundi",
                                 "Tineo", "Valdés", "Vegadeo", "Villanueva de Oscos", "Villayón"]),
 "musel": ("Musel", 24, ["Gijón", "Carreño"]),
}
def ascii_name(s): return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
