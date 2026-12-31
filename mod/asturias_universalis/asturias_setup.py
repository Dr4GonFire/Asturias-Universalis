#!/usr/bin/env python3
"""Trade goods, prices and icons. Put next to descriptor.mod and run it (no backup).

  python asturias_setup.py
  python asturias_setup.py "D:\\path\\to\\Europa Universalis IV"   if the game is not found
"""
import base64, re, struct, sys, unicodedata, zlib
from pathlib import Path

# good: concejos. [mine] = Lisandro's picks, the rest are estimates. Edit freely.
GOODS = {
    # [mine]
    "cheese": "Cabrales; Cangas de Onís; Onís; Amieva; Peñamellera Alta; Peñamellera Baja; Ponga; Morcín; Illas",
    "queso_casin": "Caso",
    "chosco": "Tineo",
    "fabes": "Colunga",
    "sidra": "Villaviciosa; Nava; Bimenes; Cabranes; Sariego; Piloña",
    "fish": "Ribadesella; Llanes; Gozón; Carreño; Cudillero; Valdés; Tapia de Casariego; "
            "Caravia; Ribadedeva; Castrillón; Muros del Nalón; Soto del Barco; Pravia; El Franco",
    "ternera": "Sobrescobio; Aller; Lena; Quirós; Teverga",
    "orizios": "Castropol",
    "manteca": "Navia",
    "steel": "Avilés; Gijón; Langreo",
    "gold": "Belmonte de Miranda",
    "wine": "Cangas del Narcea; Ibias; Pesoz",
    "iron": "Taramundi; Santa Eulalia de Oscos; Villanueva de Oscos; San Martín de Oscos",
    # estimates
    "vaques": "Somiedo; Salas; Parres; Proaza; Santo Adriano; Yernes y Tameza; Laviana; San Martín del Rey Aurelio",
    "gochu": "Allande; Noreña; Siero; Villayón",
    "grain": "Grado; Llanera; Las Regueras; Candamo; Corvera de Asturias; Ribera de Arriba; "
             "Coaña; Grandas de Salime; Vegadeo",
    "miel": "Boal; Illano",
    "naval_supplies": "Degaña; San Tirso de Abres",
    "copper": "Riosa",
    "cloth": "Oviedo",
    "glass": "Mieres",
}

# new goods: (base price, RGB colour, Spanish name, English name)
NEW = {
    "cheese": (3.5, (0.95, 0.85, 0.35), "Queso", "Cheese"),
    "queso_casin": (3.5, (0.90, 0.70, 0.30), "Queso Casín", "Casín Cheese"),
    "chosco": (3.5, (0.60, 0.20, 0.15), "Chosco", "Chosco"),
    "fabes": (3.0, (0.95, 0.95, 0.85), "Fabes", "Fabes"),
    "sidra": (3.0, (0.75, 0.80, 0.20), "Sidra", "Cider"),
    "ternera": (3.0, (0.80, 0.35, 0.35), "Ternera", "Veal"),
    "vaques": (2.5, (0.55, 0.35, 0.20), "Vaques", "Cattle"),
    "gochu": (2.5, (0.95, 0.60, 0.65), "Gochu", "Pigs"),
    "orizios": (3.0, (0.45, 0.20, 0.50), "Orizios", "Sea Urchins"),
    "manteca": (3.0, (1.00, 0.92, 0.60), "Manteca", "Butter"),
    "miel": (3.0, (0.90, 0.60, 0.10), "Miel", "Honey"),
    "steel": (4.0, (0.55, 0.60, 0.70), "Acero", "Steel"),
}

# permanent modifiers: concejo -> (key, name, effects)
MODIFIERS = {
    "Cabrales": ("queso_cabrales", "Queso de Cabrales",
                 {"trade_goods_size": 1.0, "local_tax_modifier": 0.25,
                  "province_trade_power_modifier": 0.25}),
    "Cangas de Onís": ("queso_gamoneu", "Queso Gamonéu", {"local_tax_modifier": 0.15}),
    "Onís": ("queso_gamoneu", "Queso Gamonéu", {"local_tax_modifier": 0.15}),
}

# coal that grows: (key, name, trigger, effects). Applies to Langreo (La Felguera)
COAL_CONCEJO = "Langreo"
COAL = [
    ("felguera_1", "Carbón: primeros chamizos", "NOT = { is_year = 1600 }",
     {"trade_goods_size": -0.5, "local_production_efficiency": -0.5}),
    ("felguera_2", "Carbón: minas en marcha", "is_year = 1600 NOT = { is_year = 1700 }",
     {"trade_goods_size": 0.25}),
    ("felguera_3", "La Felguera industrial", "is_year = 1700",
     {"trade_goods_size": 1.5, "local_production_efficiency": 0.3}),
]


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("_", " "))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def read(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), ("utf-8" if enc == "utf-8-sig" and raw[:3] != b"\xef\xbb\xbf" else enc)
        except UnicodeDecodeError:
            pass


VANILLA = ("grain wine wool cloth fish fur salt naval_supplies copper gold iron slaves ivory tea "
           "chinaware spices coffee cotton sugar tobacco cocoa silk dyes tropical_wood livestock "
           "incense glass paper gems coal cloves unknown").split()

GAME_DIRS = [r"C:\Program Files (x86)\Steam\steamapps\common\Europa Universalis IV",
             r"C:\Program Files\Steam\steamapps\common\Europa Universalis IV",
             r"D:\SteamLibrary\steamapps\common\Europa Universalis IV"]

# 64x64 BGRA icons, same order as NEW
ICONS = (
    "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"
    "Ja/Nd/M8Vl6Ce+Z5gd2VdN8l4wSc5x0WeJn7fLabuAo20Rkw7DqCsDxA23tAk6zPaLrnLmnhBgSRzwIS0+FDff2Gyw4h+HiO8HXg"
    "vqfiLHCTpntnnlTXsBTrPqTlrOv8mvfy0+J5toPb/ANwmUZ9rvQdIt8z152mbWD8EvUByPfrVK6ztqOiS8A1wjKC/N/mt+KX77Nq"
    "lzCy7mcaGg+vDbfgteaqynXRKTiRzjvO2ivivl7KNtK7RbCdsJw0cDPs4pfDctRsGHYZjpBjzyjGv6Ap18/z1qPJnFVolLIYPnGp"
    "8BidAGfSNH/yZaPdj4QGiBqGchj7n/OZJ8Uy168ip9P7GD9zm7XNizSfbeFK11znuM7aKfGZ853n4qNwTt0I89A4VG3U/k2JWia7"
    "CMtQhaZmMzpb/5b6V36NbVRaQ1e3t15A+xf1pm2F+8pslcBPnHeYuol8vpbwL4TtuKXk9wWwicmAddQCmPSOprrkNunbR4rnlwhK"
    "X4NGU+fDL34mvGOT4Tw4CvVDR5DG3RZxLuoYyvkNqYZnLjBetgNj4bhnG3ixPUjjWd/JPpLQ9xVZEuc6x+R1VE/MhGHnoXmVPYIe"
    "l6hlelJTt+gq+v5J1CKp9aTmT81Evmeo/RvGQTTpraXoXJ1a41LGticthqUQ/7Oo3jkmsd7ZC81bD8sRM8kGy0QcWEfNp+8RgWDy"
    "f7Ozuep+yuZs+I5LhfeYiSKn2XXtD4/p60T+4/otv4bnfMV+FriJ9x4ZB+V69iDVM4cln5XnJPY78905dRP18aegRrPuOeXqut8s"
    "XF5vD0HKoO86hdp4GfcQgtGDzsF8v5DvHVMrIY/l/fq4p+BAsYp0NqXmrVu24iL9xl3yRL6fsUslOCAwzxMxYDs+ExYR01G7w2DS"
    "9yeEXym4HUB1S+Pd9+CfQfXJ7M1ouO6CeM6Pcrof9dW578bX+fz1WHAQLqTf1I+XuB/Dz3NN65i0GmZ9oiQ976YvSxpandMqUZLv"
    "AaZRm0RtLOucQkNjCLU+xPcO9LgpNS+WNGo1vxkH/K3zBthOxahVVujoWNLZU0NLK6JcXc975kOSKO+tl0jzJfZ5HdIBq9HpMAub"
    "IvSP9Szo8BuBn1sj0vZGrPH7n4v6XfTVifPMf+a3z8os9rXkufiY5Es1InPdbd5e2EbOQq3mvb9Udml0r6h+zcOKQppLZF7HU4um"
    "FkF4B1JjP7PGBcmY61Ozosbjn3ry+F/h3+j7bzmgLdugAtnARIypKhTNi1c33lktpDvqxC0h3HNUHBtmAxNh0n+C4D/3TziWA/c8"
    "UvfN1pwX+YyxcX3ux3XM7odSwJ6HksfCw6JWZT9z7rIKZ173eFvG0uGybumyW+n/8byHRGrjqI0RvNbQ6Ec+7kzXLag15GEravbU"
    "zKjVkjGXk8d7isg4NH/HnJH8se8iMn+YR3Wo+WmXLDOlokfwG/MhU1n3Vab942HSbzxqtuwrNI3xcz7jfqrQcbIB+Z38e0GivC9x"
    "zufn7cdlwKTnqLxKboGPi9cyOVlIR3clff40ahOpxXL+0tDQHkSYe9NXaS/HM49nOcljGsayTlWSv2MJ+fvqyN9d4zvnyuTf99CR"
    "P1uPuGBBZ1dq3Uua2J6t3WEo2A4m/cdL1Zv2ELmLdY15HnjwhUS1jtSIuMAa77nkGOpNzETtNv1zytmRdpWrRNqlyNeuCbJ2hRPe"
    "AeTjbnTdmlojjj9qDtQs5LE8fWrlZW4Xk/mt/SfOkSokjx0WFdxS319hXQ0sUlF/iZ5f6zyj3rGo2aqfiuJX1WjfE0md269RTboV"
    "lmEJkr5Pc6FdmoWL/Tvt6vuNdnHOcpHrFhOZe5WplZV5XVTWM63fye3fawNN+f+WEj7Q1mYOemkVLjGitJXTPfa/58LDpNdrYNxj"
    "xOcKzv53i+rVIO0q9J9ql5GcsyrKPi7+Ex9rKP66OWAa8vcoLmujab42ljay3lC2jvMRnRKlV9DjVGoJ1OJ+h3aVknmt+yfz+nu5"
    "8K02Mhd85ZjluiuUtKs/Ye75O7RL6y/28e/VRjMtrSJOCi0tH9m/frKP/0rt+m/YIV8b2Y9VZJwcw4ayj/9q7fpvxYOO7NMScgyX"
    "/Bkfayj+N+fwfmsHzW/8+788b7ngKDgKjoKj4Cg4Co6Co+AoOAqOgqPgKDgKjv+/D/X4IK+Ho6Zeyx6lxXOsufFcY9HsuNlpi/U1"
    "6rVz/9TxoUJqnFFaUfi6PurbNXH5Y0Hav9LEuJFHdLSWmI+inpOh8XfG3GLFim/X6+ePffG4X21eE1fa0KpNVQevXjXcAqJMg9vH"
    "mzdtG28c2CbBNKhdQi2vRnF69h79yhtbd9YtWa4B/Q3fb64o/z2PlYqxQ3PzFjoGBga6fw9+/J89Cvi6UpGyNYJreQbE23Xrv9Mz"
    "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"
    "FRKKqr4dlJWdgt+WMXO8U7RSzWOaukVXyxxnzLGiptXQCJVxN1ao9yNhn1eV7/EUUfzxvxOUv+9DMbkfVY3SBNvBWaFe58/7bHWi"
    "1keuORM0Cxebq/tDpXXFKtfeXbKm1ZFSRrbnylq6ZJe1cMkuZ+WeTf3T7B+M7C+WrGlxvFgVo4OFy1TcplWk+AqqXXjcZrJCvScK"
    "4x0tPlNg1uT4binXdE4y7uqyxhf/Zu7TnzEf8Kfr3PPX+xPntG3JFm7yWFOwHIudZC3uR41/x2kI348S/lMoRv6kDZdfGyrGrIlT"
    "8n5OhFeznVzDs52Zd3XkelZf9kVxOb/9t/dC0Zbn3JWSY66qPM7EPnEgCrqIvSA0NRtSC+L7EJqaOi2oP96azm3E3nyamtzaKPge"
    "lbhPo9lE5jT7l/e9YX7Zy59pKP+PCoof94/QUfx1+yjkz4PVku1fVK6zyshzj6rI3DSQ7z+Yy/chOTfZ/qTZyK+Zy+9lrDXkz6io"
    "+HH/iPx9Uf5ue4R8O89dW/6OReTvW1L2Vxk5Tsup84nwY37Lf76M/N58rEUU/7oPzD9lfcBP5/5rfTPHX0duut80nZ+uAfgG6//S"
    "/hGFfqUVHAVHwVFwFBwFR8FRcBQc/0Efnecx83pMeS77/4/Hz+3B9r+859zXmtrM0d3ApL5bmFuLzhut3RvwXqMly6l/N/q/OTbw"
    "Xz/y5+6bOnlNGLVyP+ZczUGDHkOeyn3oKnLf+Vd//+uf6nt3906FzczMdCpUr9U2Ysku5cxLb3LbRSapNLS1O6jHFr7+Dp72/zD/"
    "GVuNlhETcqcev68Km7selWoa8fh4A21tbR4/qqz4hfUP/0jMQKEyZQxKmjh6jrF08+Nx0rqe7XqdSDn9GKNXH4S5szfP/26vpVWY"
    "7wn88vy/PyEXqeeUc2yqm9j/Qcwz4rk23H7/fg/5MW9k77Q8av1RxG07C78uA94Y2Tk9Grlyv5R48Aa82vd6peBxVPW9gW/nP/xJ"
    "HMzH+y/jHD83/vN/9ntQ2+O37fWQj71iTaP+3SbOwZzrn77Muvz+C2NuH5OMnlMypLFbz0gUC9DS0uZx9Fb0r3gdWEXFf/Y7AL8R"
    "979gzh8PJb5peekWrd61aGnLUSXKu0zQM/SM1zP0jtctbRmjW7xWHw2d0jzOa6n4cSxXHusTcxB+9v5F/vpM7SJF6gb2Hf4l/UqO"
    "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"
    "P9S5WlqvQU75Gm3U41QWnNeGo1ztoegatwFtR86jWmgE+ZxqGcNe4D5MqUren4uWtr6vrVvxCMnNQrW/+XfTNUbKPm8h67ylfH+z"
    "5F+A/ac2KCaPNVDuEfPrvKnxGAzPYRlOtel0Ld2ya3SK1dhfpKTpmSKlLC9VquWcXb6afXbhEqYXChercUxLt8wO6r9lqnVNrG0e"
    "qxBrfTV4DWxP9di+uK9rL+e4CvK9zL/it09+agNN2Qcl5XvNvAaYdEHLU85LreX8zP4bJM/N+Om63+H5czbUfRiNHnTdllqQ7G97"
    "ec6Gnsz37/lNgz+TC0VkXagk65K5es6Blod6XFYziLcW1dTUacnrfuk6v7F/m8p9V1+Feq+SuvJ9/FqK/N83Ufdp/qzfN/kjbJA/"
    "562wnIvLfDP/oLY8Lmshz+Wpo56TK87W8vMm8vuqyX9XRv6cIn9j3L8UF/nrf/PnH3y79jd/3W95xb+u9y2h+L+/Ff9PXhP6c3M/"
    "v133m3/979b7/i8eBet9C46Co+AoOAqOgqPgKDgKjoKj4Cg4Co6Co+AoOAqO/1+OQrxHC6/lpvPXJvZv+fE31v8njxYt/mXddP6Y"
    "8U/Xx2uZm5vrKP7HxgmjfvwtdU2FtnZdc/t6PQNCmo5v0qbdhIZNm8dbOjiEFS1Zku958fh4CT29r2vA//GcyMdeoVattp169z2X"
    "sWwZzl6+gsdv3+Lau4848+odDl27gVmr1qBD6KBbtU1Ned9fvRIlSuTvcav9T7VBPnZrh/qJcxYtxnOVCnRIHyRJ9VKSlFc+S8qT"
    "T98pL7z7rMz+oJIu5qgwacFS2Dm7bqW/My9SpAjP8+B7jTr/NBvkx3sZPT3fKfMXMO68J4Q7+8MXZOfk4lLOF5x9lYND957h4J0n"
    "OPnsHXZdvSOdepGTN3XpKlSpWXMS/blN4cJi/kmJfxoPotS/LVvIN7jJuBvv3qvekb9vfc4VOK98AY4/eY1Dd5/iwO3HZIOn2HPt"
    "Hraev4qtF66pVh/Nktz8Gx6hvw8oWrQo3zfk+4P/qL2MZPya/qRvNz58VD0g/FmvPuD449c4+uApDhPmg3eeYu+N+9hw+qJoq46c"
    "wvwte1QLtu6Be8NG5zQ1NbuS/7+d46v1T8Hvof5tJa2K+vqt56xdB4r3vGOPX0lHHjzHkQcvsDHrEjafvYxNZ7Kx/OAJZGzfi/lb"
    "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"
    "bIV6r+Umst/+V7m7jkJfv6zsJ7hu7KBfVn+RnavrsbDGTe/0GTXuw6Qlq6RlO/eTnh3CuoQkeLQYBf8Zd8j+c1Fn5h2y/Qtk+5fg"
    "NzELXiNT4dglRug9y5jlzXpOdi7w1vDuhuqeHVHJvhEq2kfCotEUuA9KgvvAg8IHMA+EDhB++57b4Bg5CEmXb+D047ec55C9H8H4"
    "hUvzm3fu+tzD3z+nqqHhYV1dbY5389V2r8Uxq6Ns+2a/EfsKyV/YANfJXCsG6RQpOVS3ZKWlOvo1duiWMUouWcE0u5KR5RN7D79P"
    "5HNV/UePlpyixsJ/+k3Cmykw+4w9q8Y/PoPen4Pn8BR4DEmGfYc15PtGCB/Pcq8my72GTxeYhI8WPs61/1649t1N+r8VLn13wb7z"
    "WuJDHFEs7Dqth2X4IExYsBg9h4+Gb2gEjKwcP+pXNX9U1KBmtrZ+jdNaxSsc0i5SMl72+XwGSCdy9ZyzOSt+vkfGb9WQZCpF6uvX"
    "dDlUzavDW5PwUbBuuRAOnTfCrsMqWLVaBNOGk1HNv7dU3rGxVLqyWYFp+HBV8IJnP+Jn38924DPmLLxHnYLXiJPwHn1a6IX3qDTC"
    "tVsQ+Tay7c1wG3gAHkOPCJ1nm2fc/DP2//ad1xGtFz7Apc8u8hk9JIMaNlJ58hM1yJbMms6CQ7c4spFY+r0N9KwLYBQyEJVdm+eX"
    "ruF4VaeoHtdt/gr1GHPhOWHf/c96RFG6VGWLOMOAXrAlWTl25+eLl+y7xCidemxX2bRdobLruFayabMUtm2Xw6HLJhiT3KxazEWd"
    "2ffhyzGQbJ513mtkmvB/XsNPwH3wIcEL1mmvESfgOewYPIceFXhZzoyffyZkT8T3WO5s9w5dNhCth13H1eKzUfD3MG88nf72AD3b"
    "FiEXpx5bSTZrJLsOa1U27Vaq6Pkkm7bLYNFsJmr4dUPJylbnqG4NkWPfr+yPIXJf7VJVbQ9asu8ZdKTAuc9ewrpOYt7SFbbtVsC6"
    "9WJYNI0G47ciPltGzUGt0KGwbDpd7fMmqGO+kDPJmz8zVsbPV4Fz8GG4fb//xyvHd/b1zr13iCvbPuO070R632OL4AXbhV2HlUL/"
    "atbuDYsm00nmm8EYrVsvoWdbKd5btZgPfn6+Z9WS389WWTSdqWLb0qvucFOOfyYyD4pr9J3/KVKiXKRh7T5w7rMnn79b6BP5Ldv2"
    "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"
    "tLXYHg0VWO/Ht7p/+rvv06Oh4cvGBJoY+TZOaLgH40bfFVaU7EffLIX87FVcXtYKUOtrfquXgublhJhxEBJUzkVH1GC8foU2WcDa"
    "vqTjxOMW7ad6nvIeaUD/5EkQF10HEaGVGFslEOQ3BBJiJuAxESzMQqF+BHHrJgwdtAtKB+/G/7mSy81YgvgdCH854o8ViOcM9fgj"
    "8PPtZmkjI796iv+R1eeF5IsBOashM22+KDt9EairWV1U6m14aOyo2zC8/IQoP2s5cmMaxshQLsB3MJiZ+r82NfK6ZWrkc9PE2Ou6"
    "han/VX09l4t9+xgd09FyuJuXtRTtuZwbPADb92XHgPidkjgTrGhthOpzGDcnkW/7YGD+BuTDAi4bOaGlYd8av9kfjF/KzCSovm74"
    "BcInHFSwCfLR73gtotzMZaCqYnmxt6L+oYbaq6h/Z0Xkp2LkalrSbC4lYQaoqFiiVgvo3t1EAT/fje+Tr1BTsdzBMFacFA0p2gYZ"
    "KXMR+wzmf3PTfhgT27E+ukR+hwI8UhNncOkpX4GGht2fit8E/T8ar2NI0Xbh4AGbITdjKV7jJBH5uW8fk/PKSob7hpUeRk7vEtHn"
    "eWiXxNgpXHz0eFBTs7xBa0dKSkrXYr4qQs1Kk5Jqn0yxq63puLam4gT+3W4RcYp+lzjVP/krxv/S4j1YTx/DemgT4wX6nkuKm4L4"
    "bf5U/EYGPvXF6B/CX5i3DmuSxcjx6SK6lj7KJueVFA32ks8JP2o0fr6EfR4TOQbUxP4fxbfPaAyVm6SkLLU9rPT13OcMLz+O3N4o"
    "KsheBQU5q8R/mzANTE0CUe+34//cCmRTej8lYToXHV4PGmot+CX+JP73G015d2DBJiH5KQ9jPDq8QRSH/lXta3FOWclo97DSQ5jX"
    "touK8tczfUyKmyoK8i/D+LCga63m9+Wg9plu27by1P5S0tf3nFg59CDi2yIkjmekzmNHZNgo5H8wy/WY83l7ToP46InIqQmgpmp9"
    "5c/Er6PlOIZyb3Hh1k+Yk1D3FouiIxqF4SG1nLKy0fmeClq7Bxdu5pAbzRmp80UpCTNFMRFjhP0CyjmVPqbXxLlKguaEUl3Zu2NH"
    "Zao1O2pq2I3DvMYhvz/Rb9LfIUZRZFgdZ2ToA6QJyAGuIGc11n3TONQUYVzUuJbfLPuj8bf0m8nLKwZ4uOagrm1FXyzF2J7M/OHh"
    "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"
    "7L+ezZt/ZWVhcZAwzJNtnuc+jlCon0nuIrcJDX9hnItzIc83saUageskXmfen2rGVDcXl5MjBw9+yTbGXO4hbKQHjtXS/i1bpIPb"
    "t0vEo8RYRKyW4xTbAdsu+zjHbeaZbV8Txzg/r5F5ZllKds0+znrQ+Dpzy7wyVvJx9mmJdcLfZ66nBgWhd7duP7rWrXurgqHhNrpn"
    "3jOAn5vA9j5BnvfaVq79bBTv98P4pbE+zb635qSDWnIbmm2G+1Mmli9bNqeOk9OJPt27P6Y21tsU0gfjY9/fv20bdpANMGYW4lgi"
    "viU+Ev/SwrlzJbJbiWpzEZMJn0R+LBFGrlHFNc11snmJdcB2zlyzHthG2KcZ7xBvb6VXu3ZfO9epc6WikdEOurdMEm7z8vMywojz"
    "ANnXmXPNM+EtS8z91vqV8U7N/vc8jmpDeqgtj6+3l3MHzyfk3483MjRcVr1atf1NGja8Shw8HTNixPdhU6aooqdOFbGIMeQRj8w9"
    "Y+Ej42Bu8+XcrTnn71K+EhhDJ08WPky/J1Eb7seunTp91bxJk9s1qlY9VdHYeCvxwvu/8LMheL9P9u1Qwsx737KP95M543t2kue7"
    "VlT89/sflVyvXlZRYj8r+r9uvLcSCc+34H0euZ/JT9YHz7GNJplLPpNnZmKy3s7WdnvtWrWOOteufcLV2flsy2bNrjby8LjatFGj"
    "q3xOx2uE65pb/foX6DsnHWvUOOFgb7+H8tWWCuXLF9D/45w9V7bneBnrNPl/TSTMYwgzz23tK3PtKfd71VSo18hrniWl9wHj4SXX"
    "rGv2t+P+NHv59115vxmStnQPnUh6ynOMfeV440/Ce7/wnlxT5Hvm5/uEyfOxp8pYppV4HyZ/J1iuVXi/iwDCOZZ+349kGAn7Yi8Z"
    "b2uZZxf5nhxkOzeS7/lDcP9f9qDZ97Cs4v2+BZxHKsntiTqy7lknnrJeOpJ0Zd2Q9CZf6qdH7VA6DiQZpBHGRDKQZABJP/4uSQ+5"
    "Vukg42whY3WTc1RNeZ4g26aZ4v1eN7/n3h8ldaEn+xTnjAqyrZnLOrGT762afJ9Osn6cZa7q/x/iIn+njvw3XKdUl3/LTv5tc8W/"
    "739Qch+AP3KOp8ZHSu7toNmnoJzi/V4Xxor3ezeYyhh+Sczkzysq3u8BYSj/VpkSWHV/hvcv88xMxb/vZaCZ66wn3/t/I3qKf93j"
    "oOT6vf+l/Q7+ef3z+uf1z+uf1z+v/4WXOvfzmidPTx3PdxIpxM3NT1ctbrrima48/qJeH/V3XZtfSiHjk8fRSv1CXfjzPZt+SUQt"
    "11KsAfPTVbzfs+Cv+tL62bo2DU6uy2vrlzVsX9Gh7lBLx0ZjbFxbx1Rq1H1mpUZdSbolVW7WK8m6TotEi5oNJxjbOY0ubWTO4xEN"
    "5Pq+fIk6V08h1oDV1vtL2UbkuznxfLQrb27na+feMbt2Z/+TTUbOeuY5MUvpFbEO3ZMPot/CS0IG5tyCd94d9M+8LN73SitC18S9"
    "6DpzH9qErETjkbMlt0ER39RsO+SCfYOO+RXsavC6Ble5/iedWJRV/CX2c3xn401t6rVa6+Y9/UXnuB0YvOIRRhZ+hxGF32JowVcY"
    "tu6FynvJbZXP0ntKn7y7ygHZ15T0HWW/BReUvdJOKnvNKVL2zTiv7J95Rdk/67LUP+sK+i24iL4LLqDbzP1oEZAJ5+4Tf7B2bnXQ"
    "oLyJT4k2/X96htfvavP8f02ruCR5DIklPr/AuD3AmF2SatTGH5XDCfPAxTelgYtvSAMWXQedi+94L71LnF8kfBfQM/U4us86JHjn"
    "8z4ZZ0G6Qbfkg1KX+F1Sx6itqq4Ju1U9Zh9VdY7bCa/phXDtGwrTai6b5Pawtdwe/E8+8WnbSLKvG1pW9W0RsBDj9kI5ovCV0nf5"
    "A2lQ7m3QUdgAY/Zd8RCDcj8XmMkGxJGxss33SDmGbkkH0CV+tzj2SDlKutiPLgl70C5sNdpPXYv2EevRIXITWk1ZIrUNW6XqmnRA"
    "2cA3Bka2NXkdfz2Fek/IX9vHo8Q1z0+yDorjO/+OvUeXFOK0mHCyYJDw67vwWXafsN4RfPaZd4bwHlPzS+d9M85RLHjPedfEfegc"
    "u0OtB8LN/t8pZhvJVnSYsUG8bx24FO2nrYPnxEVoPm6Bqm3oapW1c0t+/m1HXd0yrrI//Nq8rgo/yz06HxU71PMktI3snca3Dc3H"
    "0DVfqthuBa9zTxHGswJ7j9mH0Tv9NB2PEse7hD+zvXdJ2I2OUVvQMXqrwNoxajPaha8G/1broGXwIs7bhRcI4WstJ+ei+dgMNBsz"
    "j/SxQtVw2ExUsHPkMY3BCh2dVnJ/0M/XNgh8BgbG9jbuXR/buHc7Z2BsR3FUv4qsj4/ZB5r+RuRkU9Nq9fc3GpEEimGq/llX0Zs4"
    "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"
    "IJF9S8a+GeTTCyTGSZjp/Xz1ezrX2H+5tgHQsanLdS7P/eR6Z5I8nu32+8b9X3zpiBrDwIBrDQ+tMkaR+rVaXqO8IJlO2KjmmoRr"
    "ArZ7EePYLoQvbFTHfI59Aespv60UOY45F3F/8ALBu7B/iv/l2ozjOu+ZdjmTXWqbF+v6J8n1TmPZ7yv8wXOhS8n9yUYKff1qct3V"
    "neqwKC0T+0K9ak1OGtTxumxQt8MVfad2VylfXNV3bH3NoE57kg4kXtf0ndpc06/VSi18Lt63vKZfs/k1/RrNr+lVcr+gY17tUCn9"
    "ctyflaLu1xDjWWNk3hvL/RsVf9ec9+t+oK/OOQZVFLq6PBelrXp+nWKkQr3WnetSzRr3ab9RNGvgg9W/JeJ8f9nf3eQ5LBrsf9Zz"
    "7rVkOzBUzyvQq6XgfTJ0DNootPW7KrT1+pAMIBn020WbhWK7di85v7eW43zNEnPf/0zsJX1BV/F+nwxL2Se5Hqmr+PU17v9JXOTf"
    "qCX/ppUc58so/lrPriy5T0ZpuQ5hXZgofn2N+38SM8X79f3lS6z50Fb8NdeIlVzv9SFr3f+vte9/xfX9v0UfHyv/vP55/fP6H371"
    "Fc+E9NT5/xF75Pt1pJpnRP4dY/0H884469asMqxOjSqT5dqmzF+wxvnkL82ew1ZmpsF5mTOxb2c+3Jxrr5dre/MK6lpP/y9c73w0"
    "dnsri+Cs9FgAT4sl6cXbot2r4NnIlees8x5XlcqVK6eZ3/4/o4N32C3MghcmhkNSPShWfn9LUr64BunH28pbZ3aiR6fW9+T2Xg15"
    "v3LNs3pL/c/wnpEA6e2D4rfPL0nFX16E9O11fP9FEVQvr6u+vH4IQ/t1faGlJfbT4+fVa+av/m1jgibW2VuYBGfNiYIkvSpW/fSF"
    "hB9vQ3p1A9J3d/H9nRNQfnMFqq8uSz89PI2ggOFvDMuU4Wc71iUd2Ct+v+ca/iE5zopsPis9ju28+KdHZyVJ+Rhvn1/E26eXwS/l"
    "91/h7bPz+OneSXx795SkJLuICx0HGwtzntPmaqBe811B8UmfbfiH8K6oW6v60CUZ8YTyu2LltzfJ9D8DXn+Bt4/PCd6Lv74jdKB6"
    "/S1ePziDZxf34Nnl/fjxiyIpLTYYVSvZcW5wl3XwZ/f9/Gafr+1UI/DgxlxIxfffvn12UWBnfoufnMfLm0fx/e2jePOMYqAkQfXm"
    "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"
)


def make_icons(mod, game, order):
    """Extend resources.dds so that frame N belongs to trade good N."""
    rel = Path("gfx/interface/resources.dds")
    src = mod / rel if (mod / rel).exists() else game and game / rel
    if not src or not src.exists():
        print("ICONS SKIPPED: copy resources.dds into gfx\\interface and run again.")
        return 0
    raw = src.read_bytes()
    head = bytearray(raw[:128])
    width = struct.unpack_from("<I", head, 16)[0]
    if (head[:4] != b"DDS " or struct.unpack_from("<I", head, 12)[0] != 64
            or head[84:88] != bytes(4) or struct.unpack_from("<I", head, 88)[0] != 32):
        print("ICONS SKIPPED: resources.dds is not an uncompressed 32-bit strip.")
        return 0
    old = [b"".join(raw[128 + y * width * 4 + x * 256:128 + y * width * 4 + x * 256 + 256]
                    for y in range(64)) for x in range(width // 64)]
    new = zlib.decompress(base64.b64decode(ICONS))
    drawn = {g: new[i * 16384:(i + 1) * 16384] for i, g in enumerate(NEW)}
    unknown = old[len(VANILLA) - 1]
    frames = old[:len(VANILLA)]
    for i, good in enumerate(order[len(VANILLA):], len(VANILLA)):
        frames.append(drawn.get(good) or (old[i] if i < len(old) else unknown))
    struct.pack_into("<I", head, 16, len(frames) * 64)
    struct.pack_into("<I", head, 20, len(frames) * 256)
    pixels = b"".join(f[y * 256:(y + 1) * 256] for y in range(64) for f in frames)
    (mod / rel).parent.mkdir(parents=True, exist_ok=True)
    (mod / rel).write_bytes(bytes(head) + pixels)
    print(f"Icons: resources.dds now has {len(frames)} frames")
    return len(frames)


def set_frame_count(mod, game, count):
    """The game also needs noOfFrames updated in the .gfx that uses the strip."""
    files = {}
    for root in (game, mod):          # the mod's copy wins
        if root:
            files.update({p.name: p for p in (root / "interface").glob("*.gfx")})
    done = False
    for name, path in files.items():
        text, enc = read(path)

        def fix(m):
            nonlocal done
            if not re.search(r'resources\.dds"', m[0], re.I):
                return m[0]
            done = True
            return re.sub(r"(noOfFrames\s*=\s*)\d+", rf"\g<1>{count}", m[0], flags=re.I)

        fixed = re.sub(r"spriteType\s*=\s*\{[^{}]*\}", fix, text, flags=re.I)
        if fixed != text:
            (mod / "interface").mkdir(exist_ok=True)
            (mod / "interface" / name).write_bytes(fixed.encode(enc))
            print(f"Updated interface\\{name}")
    if not done:
        print("WARNING: no sprite for resources.dds found. Pass the game folder to the script.")


def block(effects):
    return "".join(f"\t{k} = {v}\n" for k, v in effects.items())


def main():
    mod = Path(__file__).resolve().parent
    candidates = sys.argv[1:] or GAME_DIRS
    game = next((Path(d) for d in candidates if (Path(d) / "interface").is_dir()), None)
    prices_file = mod / "common" / "prices" / "00_prices.txt"
    if not prices_file.exists():
        sys.exit(f"Not found: {prices_file}")
    if not (mod / "history" / "provinces").is_dir():
        sys.exit("history/provinces not found. Is this the folder with descriptor.mod?")

    files = {}
    for p in (mod / "history" / "provinces").glob("*.txt"):
        m = re.match(r"\s*(\d+)\s*-?\s*(.*)", p.stem)
        if m:
            files[int(m[1])] = (p, m[2])
    ids = {}
    for i, (p, name) in files.items():
        ids.setdefault(norm(name), set()).add(i)
    for p in (mod / "localisation").rglob("*.yml"):
        for i, name in re.findall(r'^\s*PROV(\d+):\d*\s*"([^"]*)"', read(p)[0], re.M):
            ids.setdefault(norm(name), set()).add(int(i))

    out, missing = {}, []          # path -> (text, encoding)
    coal_ids = sorted(ids.get(norm(COAL_CONCEJO), set()) & set(files))
    for good, names in GOODS.items():
        for name in (n.strip() for n in names.split(";")):
            found = sorted(ids.get(norm(name), set()) & set(files))
            if not found:
                missing.append(name)
            for i in found:
                path = files[i][0]
                text, enc = out.get(path) or read(path)
                text, n = re.subn(r"(?<![\w])trade_goods\s*=\s*\w+", f"trade_goods = {good}", text)
                top = "" if n else f"trade_goods = {good}\n"
                if name in MODIFIERS and MODIFIERS[name][0] not in text:
                    top += ("add_permanent_province_modifier = {\n"
                            f"\tname = {MODIFIERS[name][0]}\n\tduration = -1\n}}\n")
                if name == COAL_CONCEJO:
                    for key, *_ in COAL:
                        if key not in text:
                            top += f"add_province_triggered_modifier = {key}\n"
                out[path] = (top + text, enc)
                print(f"{i:>5}  {name}: {good}")

    def defined(folder):
        found = set()
        for p in (mod / "common" / folder).glob("*.txt"):
            if not p.name.startswith("zz_asturias"):
                found |= set(re.findall(r"^\s*(\w+)\s*=\s*\{", read(p)[0], re.M))
        return found

    goods = defined("tradegoods")
    common = mod / "common"
    out[common / "tradegoods" / "zz_asturias_tradegoods.txt"] = ("".join(
        f"{g} = {{\n\tcolor = {{ {r} {gr} {b} }}\n"
        "\tmodifier = { global_tax_modifier = 0.02 }\n"
        "\tprovince = { local_tax_modifier = 0.05 }\n"
        "\tchance = { factor = 0 }\n}\n"
        for g, (_, (r, gr, b), _, _) in NEW.items() if g not in goods), "cp1252")

    # prices go into the mod's own 00_prices.txt
    text, enc = read(prices_file)
    bare = re.sub(r"#.*", "", text)
    add = [g for g in NEW if not re.search(rf"^\s*{g}\s*=", bare, re.M)]
    if add:
        out[prices_file] = (text.rstrip() + "\n\n" + "".join(
            f"{g} = {{\n\tbase_price = {NEW[g][0]}\n}}\n" for g in add), enc)

    # trade good order = icon order (files load by name)
    defs = {}
    if game:
        defs.update({p.name: p for p in (game / "common" / "tradegoods").glob("*.txt")})
    defs.update({p.name: p for p in (common / "tradegoods").glob("*.txt")})
    defs.pop("zz_asturias_tradegoods.txt", None)
    order = []
    for name in sorted(defs):
        order += re.findall(r"^(\w+)\s*=\s*\{", read(defs[name])[0], re.M)
    order = list(dict.fromkeys(order)) if len(order) >= len(VANILLA) else VANILLA + [
        g for g in order if g not in VANILLA]
    order += [g for g in NEW if g not in order]

    mods = {k: (label, eff) for k, label, eff in MODIFIERS.values()}
    out[common / "event_modifiers" / "zz_asturias_modifiers.txt"] = (
        "".join(f"{k} = {{\n{block(e)}}}\n" for k, (_, e) in mods.items()), "cp1252")
    if coal_ids:
        out[common / "province_triggered_modifiers" / "zz_asturias_coal.txt"] = ("".join(
            f"{k} = {{\n\tpotential = {{ province_id = {coal_ids[0]} }}\n"
            f"\ttrigger = {{ {t} }}\n{block(e)}}}\n" for k, _, t, e in COAL), "cp1252")

    labels = {**{k: v[0] for k, v in mods.items()}, **{k: n for k, n, *_ in COAL}}
    for lang, col in (("english", 3), ("spanish", 2)):
        lines = [f"l_{lang}:"]
        lines += [f' {g}:0 "{v[col]}"' for g, v in NEW.items()]
        lines += [f' {k}:0 "{v}"' for k, v in labels.items()]
        out[mod / "localisation" / f"zz_asturias_goods_l_{lang}.yml"] = (
            "\n".join(lines) + "\n", "utf-8-sig")

    for path, (text, enc) in out.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode(enc))
    old_prices = common / "prices" / "zz_asturias_prices.txt"   # from the earlier script
    if old_prices.exists():
        old_prices.unlink()
        print("Removed zz_asturias_prices.txt")
    frames = make_icons(mod, game, order)
    if frames:
        set_frame_count(mod, game, frames)
    if missing:
        print("\nNOT FOUND in your mod:", ", ".join(missing))
    print("\nDone.")


if __name__ == "__main__":
    main()
    input("Press Enter to close...")
