"""Body control names and the MakeHuman targets used by the offline asset build."""
POSE_GAINS={"pose_shoulder":"Плечо и подмышка","pose_back":"Лопатки и трапеции",
            "pose_elbow":"Локоть и мышцы руки","pose_wrist":"Запястье и предплечье",
            "pose_leg":"Коррекция ног целиком","pose_spine":"Позвоночник и шея",
            "pose_glutes":"Объём ягодиц в позе","pose_thighs":"Объём мышц бедра в позе"}
REGIONS = {
    "physique": "Телосложение и пропорции", "neck": "Шея", "chestwall": "Плечи и грудь",
    "back": "Спина", "abdomen": "Живот и бока", "pelvic": "Таз и ягодицы",
    "arms": "Плечо и предплечье", "hands": "Кисти и пальцы", "thighs": "Бёдра",
    "calves": "Голени и стопы", "head_detail": "Голова и черты лица",
}

# {side} is expanded into two independent, mirrored authored targets.
NATIVE = {
    "physique": [
        ("rib_depth","Глубина грудной клетки","torso/torso-scale-depth-incr"),
        ("rib_width","Ширина грудной клетки","torso/torso-scale-horiz-incr"),
        ("torso_length","Длина корпуса","measure/measure-napetowaist-dist-incr"),
        ("v_shape","V-образный силуэт","torso/torso-vshape-incr"),
        ("waist_girth","Обхват талии","measure/measure-waist-circ-incr"),
        ("fat_mass","Подкожный жир","macrodetails/universal-{sex}-young-averagemuscle-maxweight"),
        ("lean_mass","Общая мышечная масса","macrodetails/universal-{sex}-young-maxmuscle-averageweight")],
    "neck": [("neck_length","Длина шеи","neck/neck-scale-vert-incr"),
             ("neck_width","Ширина шеи","neck/neck-scale-horiz-incr"),
             ("neck_depth","Глубина шеи","neck/neck-scale-depth-incr"),
             ("submental","Мягкие ткани под подбородком","neck/neck-double-incr")],
    "chestwall": [("underbust","Обхват под грудью","measure/measure-underbust-circ-incr"),
                  ("bust_spacing","Расстояние между грудями","breast/breast-dist-incr"),
                  ("bust_height","Высота груди","breast/breast-trans-up"),
                  ("bust_pole","Наполнение верхнего полюса","breast/breast-volume-vert-up"),
                  ("nipple_size","Размер сосков","breast/nipple-size-incr"),
                  ("nipple_tip","Выступ сосков","breast/nipple-point-incr")],
    "abdomen": [("ab_tone","Тонус брюшной стенки","stomach/stomach-tone-incr"),
                ("navel_depth","Глубина пупка","stomach/stomach-navel-in"),
                ("navel_height","Высота пупка","stomach/stomach-navel-up")],
    "pelvic": [("hip_depth","Глубина таза","hip/hip-scale-depth-incr"),
               ("hip_height","Высота таза","hip/hip-scale-vert-incr"),
               ("glute_volume","Объём ягодиц","buttocks/buttocks-volume-incr")],
    "arms": [("upperarm_length","Длина плеча","measure/measure-upperarm-length-incr"),
             ("forearm_length","Длина предплечья","measure/measure-lowerarm-length-incr"),
             ("upperarm_fat","Мягкие ткани плеча","armslegs/{side}-upperarm-fat-incr"),
             ("forearm_fat","Мягкие ткани предплечья","armslegs/{side}-lowerarm-fat-incr")],
    "hands": [("wrist_girth","Обхват запястья","measure/measure-wrist-circ-incr"),
              ("palm_size","Размер кисти","armslegs/{side}-hand-scale-incr"),
              ("digit_length","Длина пальцев","armslegs/{side}-hand-fingers-length-incr"),
              ("digit_width","Толщина пальцев","armslegs/{side}-hand-fingers-diameter-incr"),
              ("digit_spacing","Расстояние между пальцами","armslegs/{side}-hand-fingers-distance-incr")],
    "thighs": [("femur_length","Длина бедра","armslegs/upperlegs-height-incr"),
               ("thigh_fat","Мягкие ткани бедра","armslegs/{side}-upperleg-fat-incr"),
               ("knee_alignment","Ось колена","armslegs/{side}-leg-valgus-incr"),
               ("knee_girth","Обхват колена","measure/measure-knee-circ-incr")],
    "calves": [("tibia_length","Длина голени","armslegs/lowerlegs-height-incr"),
               ("calf_fat","Мягкие ткани голени","armslegs/{side}-lowerleg-fat-incr"),
               ("ankle_girth","Обхват щиколотки","measure/measure-ankle-circ-incr"),
               ("foot_width","Ширина стопы","armslegs/{side}-foot-scale-horiz-incr"),
               ("foot_depth","Длина стопы","armslegs/{side}-foot-scale-depth-incr"),
               ("instep","Высота подъёма","armslegs/{side}-foot-scale-vert-incr")],
    "head_detail": [("cranium_depth","Глубина черепа","head/head-scale-depth-incr"),
                    ("temple","Виски","forehead/forehead-temple-incr"),
                    ("malar_soft","Объём щёк","cheek/{side}-cheek-volume-incr"),
                    ("ear_lobe","Мочка уха","ears/{side}-ear-lobe-incr"),
                    ("ear_wing","Отстояние уха","ears/{side}-ear-wing-incr"),
                    ("lower_lid","Объём нижнего века","eyes/{side}-eye-bag-incr"),
                    ("nasal_tip","Ширина кончика носа","nose/nose-point-width-incr"),
                    ("nasal_hump","Горбинка носа","nose/nose-hump-incr"),
                    ("lower_lip","Объём нижней губы","mouth/mouth-lowerlip-volume-incr"),
                    ("upper_lip","Объём верхней губы","mouth/mouth-upperlip-volume-incr")],
}

# Each entry identifies one visible belly or group of superficial fibers. Coordinates
# are left-side landmarks on the neutral HM08 surface, in Blender metres. Width and
# peak displacement are in metres. The builder mirrors fields for the opposite side.
MUSCLES = {
    "head_detail": [
        ("masseter","Жевательная мышца",(.068,-.035,1.617),(.057,-.031,1.561),.018,.0055),
        ("temporalis","Височная мышца",(.071,-.017,1.701),(.068,-.032,1.657),.021,.0035)],
    "neck": [
        ("scm","Грудино-ключично-сосцевидная",(.049,.018,1.56),(.021,-.030,1.454),.012,.0055),
        ("splenius","Ременная мышца шеи",(.035,.078,1.55),(.055,.092,1.465),.021,.0045),
        ("sternohyoid","Грудино-подъязычная",(.012,-.039,1.520),(.014,-.028,1.458),.011,.003)],
    "chestwall": [
        ("delt_front","Дельтовидная · передний пучок",(.153,-.016,1.426),(.231,-.014,1.338),.034,.012),
        ("delt_side","Дельтовидная · средний пучок",(.192,.027,1.433),(.255,.026,1.343),.038,.014),
        ("delt_rear","Дельтовидная · задний пучок",(.161,.091,1.416),(.235,.083,1.335),.034,.012),
        ("pec_upper","Большая грудная · ключичная часть",(.032,-.061,1.395),(.151,-.053,1.378),.030,.010),
        ("pec_sternal","Большая грудная · грудинная часть",(.028,-.095,1.298),(.148,-.078,1.340),.042,.012),
        ("serratus","Передняя зубчатая",(.137,-.057,1.222),(.157,-.051,1.310),.026,.007)],
    "back": [
        ("trap_upper","Трапециевидная · верх",(.032,.086,1.494),(.154,.091,1.432),.026,.010),
        ("trap_mid","Трапециевидная · середина",(.026,.111,1.363),(.118,.123,1.394),.032,.009),
        ("trap_lower","Трапециевидная · низ",(.026,.102,1.218),(.085,.124,1.365),.025,.008),
        ("infraspinatus","Подостная",(.071,.125,1.366),(.145,.107,1.377),.025,.007),
        ("teres","Большая круглая",(.109,.108,1.319),(.163,.088,1.36),.022,.008),
        ("lat_side","Широчайшая · боковой контур",(.081,.085,1.125),(.155,.094,1.313),.043,.014),
        ("erector","Разгибатели позвоночника",(.032,.104,1.013),(.033,.107,1.274),.022,.009)],
    "abdomen": [
        ("rectus_upper","Прямая мышца живота · верх",(.032,-.097,1.230),(.036,-.104,1.190),.024,.007),
        ("rectus_mid","Прямая мышца живота · середина",(.034,-.101,1.169),(.036,-.099,1.120),.025,.008),
        ("rectus_lower","Прямая мышца живота · низ",(.031,-.102,1.095),(.029,-.096,1.021),.027,.007),
        ("oblique","Наружная косая",(.139,-.047,1.183),(.092,-.069,1.032),.041,.010)],
    "pelvic": [
        ("glute_max","Большая ягодичная",(.069,.134,.949),(.120,.121,.855),.060,.018),
        ("glute_med","Средняя ягодичная",(.137,.082,1.005),(.165,.074,.913),.035,.010),
        ("tfl","Напрягатель широкой фасции",(.141,-.049,.996),(.175,-.041,.883),.027,.008)],
    "arms": [
        ("biceps_long","Бицепс · длинная головка",(.235,-.015,1.346),(.321,-.009,1.243),.029,.012),
        ("biceps_short","Бицепс · короткая головка",(.215,-.019,1.338),(.296,-.019,1.254),.025,.010),
        ("brachialis","Плечевая",(.276,.013,1.307),(.340,-.003,1.234),.022,.009),
        ("triceps_long","Трицепс · длинная головка",(.212,.076,1.345),(.302,.076,1.250),.027,.012),
        ("triceps_medial","Трицепс · медиальная головка",(.291,.053,1.267),(.337,.040,1.218),.018,.006),
        ("anconeus","Локтевая мышца",(.353,.051,1.234),(.372,.030,1.193),.016,.005),
        ("pronator","Круглый пронатор",(.336,-.009,1.203),(.383,-.048,1.170),.016,.005),
        ("triceps_lateral","Трицепс · латеральная головка",(.255,.063,1.338),(.337,.062,1.247),.026,.011),
        ("brachioradialis","Плечелучевая",(.356,.007,1.226),(.444,-.096,1.129),.022,.008),
        ("forearm_flex","Сгибатели предплечья",(.344,-.015,1.196),(.443,-.111,1.10),.027,.008),
        ("forearm_ext","Разгибатели предплечья",(.389,.012,1.188),(.467,-.104,1.11),.027,.008)],
    "hands": [
        ("thenar","Возвышение большого пальца",(.480,-.164,1.064),(.469,-.202,1.059),.015,.004),
        ("hypothenar","Возвышение мизинца",(.504,-.160,1.051),(.529,-.200,1.027),.014,.0035),
        ("interosseus","Первая тыльная межкостная",(.478,-.203,1.075),(.505,-.233,1.050),.012,.0035)],
    "thighs": [
        ("rectus_femoris","Прямая мышца бедра",(.109,-.074,.796),(.137,-.067,.558),.039,.014),
        ("vastus_lateralis","Латеральная широкая",(.176,-.020,.802),(.187,-.034,.562),.038,.014),
        ("vastus_medialis","Медиальная широкая",(.098,-.048,.642),(.113,-.040,.528),.031,.011),
        ("sartorius","Портняжная",(.149,-.072,.833),(.097,-.043,.586),.017,.006),
        ("adductor","Приводящие бедра",(.046,.005,.807),(.089,-.001,.633),.034,.012),
        ("gracilis","Тонкая мышца бедра",(.055,.024,.764),(.106,.030,.529),.019,.005),
        ("biceps_femoris","Двуглавая мышца бедра",(.146,.109,.791),(.170,.071,.555),.034,.013),
        ("semitend","Полусухожильная",(.083,.103,.794),(.116,.067,.547),.027,.010),
        ("semimemb","Полуперепончатая",(.067,.080,.757),(.104,.052,.579),.025,.009)],
    "calves": [
        ("gastroc_med","Икроножная · медиальная головка",(.130,.103,.439),(.146,.096,.325),.028,.012),
        ("gastroc_lat","Икроножная · латеральная головка",(.176,.099,.441),(.191,.086,.343),.026,.011),
        ("soleus","Камбаловидная",(.181,.080,.351),(.184,.067,.182),.025,.009),
        ("tibialis","Передняя большеберцовая",(.173,-.019,.442),(.184,-.013,.216),.018,.007),
        ("fibularis","Малоберцовые",(.207,.039,.423),(.204,.036,.221),.019,.007),
        ("toe_extensor","Короткий разгибатель пальцев стопы",(.199,-.011,.063),(.192,-.084,.044),.015,.003),
        ("abductor_hallucis","Мышца, отводящая большой палец стопы",(.162,-.010,.041),(.155,-.090,.035),.016,.004)],
}

SOFT_TISSUE={
    "abdomen":[("belly_soft","Объём мягких тканей живота"),("flank_soft","Полнота боков")],
    "pelvic":[("seat_soft","Подкожный слой ягодиц")],
    "thighs":[("thigh_soft","Общая полнота верхней части бёдер")],
    "arms":[("arm_soft","Общая полнота верхней части рук")],
}
GROUPS={k:(label,[]) for k,label in REGIONS.items()}
PAIRS={}
SOURCE={}
for group,rows in NATIVE.items():
    for key,label,path in rows:
        if "{side}" in path:
            PAIRS[key]=(key+"_l",key+"_r")
            for side,member in zip(("l","r"),PAIRS[key]):
                SOURCE[member]=[path.format(side=side)]
                GROUPS[group][1].append((member,label))
        else:
            SOURCE[key]=[path.format(sex=s) for s in ("female","male")] if "{sex}" in path else [path]
            GROUPS[group][1].append((key,label))
for group,rows in MUSCLES.items():
    for key,label,*_ in rows:
        PAIRS[key]=(key+"_l",key+"_r")
        GROUPS[group][1].extend((member,label) for member in PAIRS[key])
for group,rows in SOFT_TISSUE.items(): GROUPS[group][1].extend(rows)
CHEST_CONTROLS=[("sternum_depth","Глубина грудины"),("sternum_width","Ширина грудины"),
                ("sternum_height","Высота грудины")]
for key,label in (("pec_insertion","Внутренний край грудной мышцы"),("pec_level","Высота грудной мышцы")):
    PAIRS[key]=(key+"_l",key+"_r")
    CHEST_CONTROLS.extend((member,label) for member in PAIRS[key])
GROUPS["chestwall"][1][:0]=CHEST_CONTROLS
REGIONAL={key for _,rows in GROUPS.values() for key,_ in rows}
PAIR_OF={member:base for base,members in PAIRS.items() for member in members}

# Each preset overwrites the same small set so switching back to neutral is reversible.
BUILD_NAMES={"balanced":"Среднее","lean":"Стройное","athletic":"Атлетическое","full":"Полное"}
BUILD_FIELDS=("lean_mass","fat_mass","v_shape","ab_tone","glute_volume",
              "belly_soft","flank_soft","seat_soft","thigh_soft","arm_soft")
BUILDS={"balanced":(0,0,0,0,0,0,0,0,0,0),"lean":(-.18,-.82,-.08,.12,-.12,0,0,0,0,0),
        "athletic":(.94,-.43,.44,.54,.16,0,0,0,0,0),"full":(.06,.80,-.12,-.18,.27,.68,.80,.62,.65,.56)}

SEARCH_TERMS={
    "rectus_upper":"пресс кубики", "rectus_mid":"пресс кубики", "rectus_lower":"пресс кубики",
    "oblique":"косые пресс", "gastroc_med":"икра икры", "gastroc_lat":"икра икры",
    "soleus":"икры", "rectus_femoris":"квадрицепс", "vastus_lateralis":"квадрицепс",
    "vastus_medialis":"квадрицепс", "delt_front":"дельты", "delt_side":"дельты",
    "delt_rear":"дельты", "lat_side":"крылья широчайшие", "erector":"поясница",
    "lean_mass":"мускулатура мышцы", "fat_mass":"полнота вес",
}
