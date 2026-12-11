"""Portable character contract. Coordinates in Blender are metres, Z up, front -Y."""
import math
import random
from . import regions
from . import pelvic_anatomy

VERSION = 1
BASE = "atelier.hm08.1"
# key, Russian label, group. Signed controls use a neutral value of zero.
GROUPS = {
    "body": ("Тело", [
        ("height", "Рост"), ("frame", "Телосложение"), ("shoulders", "Ширина плеч"),
        ("hips", "Ширина таза"), ("waist", "Талия"), ("chest", "Объём груди"),
        ("limbs", "Полнота конечностей"), ("legs", "Длина ног"), ("feet", "Стопы"),
        ("pectorals","Грудные мышцы"),("lats","Широчайшие мышцы")]),
    "face": ("Лицо", [
        ("jaw", "Челюсть"), ("chin", "Подбородок"), ("cheeks", "Скулы"),
        ("forehead", "Лоб"), ("eyes", "Размер глаз"), ("spacing", "Расстояние глаз"),
        ("tilt", "Наклон глаз"), ("nose", "Ширина носа"), ("bridge", "Профиль носа"),
        ("lips", "Полнота губ"), ("mouth", "Ширина рта"), ("ears", "Размер ушей"),
        ("eyefold_l","Складка левого века"),("eyefold_r","Складка правого века"),
        ("epicanthus_l","Левый эпикантус"),("epicanthus_r","Правый эпикантус"),
        ("nostrils","Ширина ноздрей"),("cupidsbow","Изгиб верхней губы"),
        ("philtrum","Рельеф под носом"),("chin_cleft","Ямочка подбородка")]),
    "expression": ("Мимика", [
        ("blink_l", "Левое веко"), ("blink_r", "Правое веко"), ("smile", "Улыбка"),
        ("speak", "Открытие рта"), ("pucker", "Губы трубочкой"), ("brow", "Подъём бровей")]),
    "surface": ("Материалы", [
        ("tone", "Тон кожи"), ("roughness", "Матовая кожа"), ("freckles", "Веснушки"),
        ("hair_tone", "Цвет волос"), ("iris", "Цвет глаз")]),
    "groom": ("Волосы", [("length", "Длина прядей"), ("volume", "Объём причёски")]),
    "adult": ("Анатомия", [("size", "Размер модуля"), ("projection", "Выступ"),
                            ("softness", "Вторичная динамика")]),
}
GROUPS.update(regions.GROUPS)
GROUPS["adult"][1].extend(pelvic_anatomy.CONTROLS.items())
GROUPS["pose_response"]=("Коррекция позы",list(regions.POSE_GAINS.items()))
PARAMS = {k: g for g, (_, rows) in GROUPS.items() for k, _ in rows}
LABELS = {k: label for _, rows in GROUPS.values() for k, label in rows}
UNIPOLAR = {"blink_l", "blink_r", "smile", "speak", "pucker", "freckles", "softness"}
UNIPOLAR.update(k for rows in regions.SOFT_TISSUE.values() for k,_ in rows)
UNIPOLAR.update(regions.POSE_GAINS)
CHOICES = {"hair": ("short", "long", "none"), "anatomy": ("none", "external_m", "external_f"),
           "interior": ("off","on","pelvis"),
           "shirt": ("on", "off"), "trousers": ("on", "off"), "shoes": ("on", "off"),
           "underwear": ("on", "off"), "beard": ("off", "on"), "bodyhair": ("off", "on")}
STYLES = {"real": "Реализм", "k_rpg": "Корейская RPG", "j_rpg": "Японская RPG"}

def preset(style="real", form="f"):
    if style not in STYLES or form not in ("m", "f"):
        raise ValueError("Неизвестный пресет")
    f = form == "f"
    p = dict.fromkeys(PARAMS, 0.0)
    p.update(dict.fromkeys(regions.POSE_GAINS,1.0))
    p.update(frame=-0.87 if f else 0.87, shoulders=-0.18 if f else 0.24,
             hips=0.36 if f else -0.22, waist=-0.3 if f else 0.18,
             chest=0.45 if f else 0.0, jaw=-0.18 if f else 0.5,
             height=-0.22 if f else 0.26, softness=0.32, freckles=0.12)
    if style != "real":
        p.update(eyes=0.38 if style == "k_rpg" else 0.86, bridge=-0.18,
                 jaw=p["jaw"]-0.32, chin=-0.18, cheeks=0.26, tilt=0.25,
                 waist=-0.38, legs=0.32, iris=0.28, roughness=-0.18)
    a = {k: v[0] for k, v in CHOICES.items()}
    a.update(hair="none",shirt="off",trousers="off",underwear="off",shoes="off",
             anatomy="external_f" if f else "external_m")
    return dict(version=VERSION, base=BASE, style=style, form=form, params=p, assets=a)

def validated(data):
    if not isinstance(data, dict) or data.get("version") != VERSION or data.get("base") != BASE:
        raise ValueError("Неизвестная версия рецепта или базовой модели")
    r = preset(data.get("style", "real"), data.get("form", "f"))
    for field, dest in (("params", r["params"]), ("assets", r["assets"])):
        entries = data.get(field, {})
        if not isinstance(entries, dict):
            raise ValueError("Некорректное поле " + field)
        for k, v in entries.items():
            if k not in dest:
                raise ValueError("Отсутствует в каталоге: " + str(k))
            if field == "params":
                if type(v) not in (int, float) or not math.isfinite(v) or not (0 if k in UNIPOLAR else -1) <= v <= 1:
                    raise ValueError("Недопустимое значение: " + k)
            elif v not in CHOICES[k]:
                raise ValueError("Отсутствует ассет: " + str(v))
            dest[k] = v
    custom=data.get("custom",{})
    if not isinstance(custom,dict): raise ValueError("Некорректная библиотека художника")
    for name,item in custom.items():
        if not isinstance(name,str) or not name.startswith("user_") or not isinstance(item,dict):
            raise ValueError("Некорректный пользовательский ассет")
        if item.get("kind") not in ("morph","garment"): raise ValueError("Неизвестный тип ассета")
        if item["kind"]=="morph":
            value=item.get("value",0)
            if not isinstance(value,(int,float)) or not math.isfinite(value) or not -1<=value<=1:
                raise ValueError("Недопустимый вес морфа")
        r.setdefault("custom",{})[name]=item
    return r

def randomized(recipe, locked, seed):
    r = validated(recipe)
    rng = random.Random(seed)
    if "body" not in locked:
        build=rng.choice(list(regions.BUILDS.values()))
        r["params"].update((k,round(v*rng.uniform(.65,1.),3)) for k,v in zip(regions.BUILD_FIELDS,build))
        for region,rows in regions.MUSCLES.items():
            if region=="head_detail": continue
            strength=.4*build[0]+rng.uniform(-.12,.18)
            for base,*_ in rows:
                v=round(strength+rng.uniform(-.09,.09),3)
                for member in regions.PAIRS[base]: r["params"][member]=v
    for k, group in PARAMS.items():
        if group in ("body", "face", "surface") and group not in locked:
            if k in ("frame","chest"):
                base=preset(r["style"],r["form"])["params"][k]
                r["params"][k]=round(min(1,max(-1,base+rng.uniform(-.12,.22))),3)
                continue
            r["params"][k] = round(rng.uniform(0 if k in UNIPOLAR else -0.8, 0.8), 3)
    return r
