"""Hand-curated per-concejo data: demonyms (culture names), 2026 mayors, comarca grouping (trade nodes), name helpers."""
import re, unicodedata

# demonym used as culture name (display) -- from memory/common usage; several are best guesses, see ROADMAP/notes
DEMONYM = {
 "Allande": "Allandés", "Aller": "Allerano", "Amieva": "Amievano", "Avilés": "Avilesino", "Belmonte de Miranda": "Belmontino",
 "Bimenes": "Bimenense", "Boal": "Boalés", "Cabrales": "Cabraliego", "Cabranes": "Cabranés", "Candamo": "Candamín",
 "Cangas del Narcea": "Cangués del Narcea", "Cangas de Onís": "Cangués de Onís", "Caravia": "Caraviego", "Carreño": "Carreñense",
 "Caso": "Casín", "Castrillón": "Castrillonense", "Castropol": "Castropolense", "Coaña": "Coañés", "Colunga": "Colunguense",
 "Corvera de Asturias": "Corverano", "Cudillero": "Cudillerense", "Degaña": "Degañés", "El Franco": "Francotano", "Gijón": "Gijonés",
 "Gozón": "Gozoniego", "Grado": "Gradense", "Grandas de Salime": "Grandalés", "Ibias": "Ibiense", "Illano": "Illanés",
 "Illas": "Illense", "Langreo": "Langreano", "Laviana": "Lavianés", "Lena": "Lenense", "Valdés": "Valdesano", "Llanera": "Llanerense",
 "Llanes": "Llanisco", "Mieres": "Mierense", "Morcín": "Morciniego", "Muros de Nalón": "Murense", "Nava": "Navense",
 "Navia": "Naviego", "Noreña": "Noreñense", "Onís": "Onisense", "Oviedo": "Ovetense", "Parres": "Parresano",
 "Peñamellera Alta": "Peñamellerano Alto", "Peñamellera Baja": "Peñamellerano Bajo", "Pesoz": "Pesozano", "Piloña": "Piloñés",
 "Ponga": "Pongueto", "Pravia": "Pravianés", "Proaza": "Proacés", "Quirós": "Quirosano", "Las Regueras": "Reguerano",
 "Ribadedeva": "Ribadedevano", "Ribadesella": "Riosellano", "Ribera de Arriba": "Riberano", "Riosa": "Riosano", "Salas": "Salense",
 "San Martín del Rey Aurelio": "Maureliano", "San Martín de Oscos": "Oscense de San Martín", "Santa Eulalia de Oscos": "Oscense de Santa Eulalia",
 "San Tirso de Abres": "Abrense", "Santo Adriano": "Adrianense", "Sariego": "Sariegano", "Siero": "Sierense", "Sobrescobio": "Sobrescobiense",
 "Somiedo": "Somedano", "Soto del Barco": "Sotobarquense", "Tapia de Casariego": "Tapiego", "Taramundi": "Taramundés", "Teverga": "Tevergano",
 "Tineo": "Tinetense", "Vegadeo": "Vegadense", "Villanueva de Oscos": "Oscense de Villanueva", "Villaviciosa": "Maliayo",
 "Villayón": "Villayonés", "Yernes y Tameza": "Tamezano",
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
