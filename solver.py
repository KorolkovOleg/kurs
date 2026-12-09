"""Exact arithmetic for the four optimization problems in section 3.3."""
from fractions import Fraction
from itertools import product
import re


class InputError(ValueError):
    pass


def number(raw, label, *, minimum=0, maximum=1_000_000, integer=False, positive=False):
    try:
        text = str(raw).strip().replace(',', '.')
        if len(text) > 16 or not text.replace('.', '', 1).isascii() or not text.replace('.', '', 1).isdigit():
            raise ValueError
        value = Fraction(text)
        if value < minimum or value > maximum or (positive and value == 0) or (integer and value.denominator != 1):
            raise ValueError
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        constraint = 'целое число' if integer else 'число'
        interval = f'от {minimum} до {maximum}' if not positive else f'больше нуля и не больше {maximum}'
        raise InputError(f'«{label}» — {constraint} {interval}.') from exc
    return int(value) if integer else value


def rows(data, count):
    value = data.get('rows')
    if not isinstance(value, list) or len(value) != count or any(not isinstance(row, dict) for row in value):
        raise InputError(f'Ожидается {count} строк исходных данных.')
    return value


def name(row):
    value = row.get('name')
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
        raise InputError('У каждой строки должно быть наименование длиной от 1 до 100 знаков.')
    return value.strip()


def distinct(names):
    if len(set(names)) != len(names):
        raise InputError('Наименования строк должны различаться.')


def require(keys, labels, source):
    return [number(source.get(key), label) for key, label in zip(keys, labels)]


def record(headers, table, metrics, note, **extra):
    def plain(cell):
        return float(cell) if isinstance(cell, Fraction) else cell
    return dict(headers=headers, rows=[[plain(cell) for cell in row] for row in table],
                metrics=[dict(label=k, value=plain(v), unit=u) for k,v,u in metrics], note=note, **extra)


def ranking(data):
    projects = rows(data, 10)
    names = [name(row) for row in projects]
    distinct(names)
    weights = [number(data.get(key), label, positive=True)
               for key, label in zip(('wRevenue','wStaff','wTime'),('Вес выручки','Вес кадров','Вес срока'))]
    weights = [w/sum(weights) for w in weights]
    values = []
    for row in projects:
        values.append([number(row.get('revenue'), 'Выручка', positive=True),
                       number(row.get('staff'), 'Доступные работники', integer=True, positive=True),
                       1/number(row.get('time'), 'Срок', integer=False, positive=True)])
    totals = [sum(column) for column in zip(*values)]
    local = [[v/total for v,total in zip(line,totals)] for line in values]
    score = [sum(w*u for w,u in zip(weights,line)) for line in local]
    order = sorted(range(10), key=lambda i: score[i], reverse=True)
    table = [[place,names[i],*local[i],score[i]] for place,i in enumerate(order,1)]
    leaders = [dict(id=str(i+1), name=names[i], weight=str(score[i])) for i in order[:5]]
    return record(['Место', 'Заказ', 'По выручке', 'По кадрам', 'По сроку', 'Итоговый вес'],table,
                  [('Лидер',names[order[0]],''),('Вес лидера',score[order[0]],''),('Заказов в рейтинге',10,'')],
                  'Пять лидеров доступны для формирования портфеля. При равном весе сохраняется порядок ввода.',
                  leaders=leaders)


def portfolio(data):
    candidates = rows(data,5)
    names = [name(row) for row in candidates]
    distinct(names)
    raw_weights = [r.get('weight') for r in candidates]
    try:
        weights = []
        for raw in raw_weights:
            text = str(raw)
            if not re.fullmatch(r'(?:[0-9]{1,660}/[0-9]{1,660}|[0-9]{1,10}(?:[.,][0-9]{1,16})?)', text):
                raise ValueError
            weights.append(Fraction(text.replace(',', '.')))
        if any(not 0 < w <= 1 for w in weights):
            raise ValueError
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise InputError('Сначала рассчитайте рейтинг, чтобы получить веса пяти заказов.') from exc
    limits = require(('budget','profit','labor','risk'),
                     ('Доступный бюджет','Порог прибыли','Лимит труда','Лимит риска'), data)
    vectors = [require(('budget','profit','labor','risk'), ('Бюджет','Прибыль','Труд','Риск'), row)
               for row in candidates]
    urgency = [number(r.get('urgency'), 'Срочность', minimum=1, maximum=3, integer=True) for r in candidates]
    def pick(key,label):
        return number(data.get(key),label,maximum=5,integer=True)
    dependent, prerequisite = pick('dependent','Зависимый заказ'),pick('prerequisite','Требуемый заказ')
    left,right = pick('alternativeA','Первый взаимоисключаемый заказ'),pick('alternativeB','Второй взаимоисключаемый заказ')
    for a,b in ((dependent,prerequisite),(left,right)):
        if bool(a)!=bool(b) or (a and a==b):
            raise InputError('Укажите два разных заказа в каждой паре или выключите ограничение для обоих полей.')
    options = []
    for bits in product((0,1), repeat=5):
        if dependent and bits[dependent-1] > bits[prerequisite-1]:
            continue
        if left and bits[left-1]+bits[right-1] != 1:
            continue
        if any(level==3 and not selected for level,selected in zip(urgency,bits)):
            continue
        totals = [sum(bit*v for bit,v in zip(bits,col)) for col in zip(*vectors)]
        if totals[0]<=limits[0] and totals[1]>limits[1] and totals[2]<=limits[2] and totals[3]<=limits[3]:
            options.append((sum(x*w for x,w in zip(bits,weights)),bits,totals))
    if not options:
        raise InputError('Допустимого портфеля нет. Проверьте лимиты, обязательные заказы и связи между ними.')
    value,bits,totals = max(options, key=lambda a:a[0])
    table = [[n,w,*v,'Да' if bit else '—'] for n,w,v,bit in zip(names,weights,vectors,bits)]
    projects = [n for n,bit in zip(names,bits) if bit]
    return record(['Заказ','Вес','Бюджет, млн руб.','Прибыль, млн руб.','Труд, чел.-ч','Риск, баллы','Выбран'],
                  table,[('Суммарный вес',value,''),('Прибыль',totals[1],'млн руб.'),
                         ('Бюджет',totals[0],'млн руб.'),('Труд',totals[2],'чел.-ч'),('Риск',totals[3],'балл.')],
                  f'Проверено 32 комбинации, допустимых — {len(options)}. Выбранные заказы доступны в планировании.',
                  projects=projects)


def production(data):
    items=rows(data,3)
    names=[name(row) for row in items]
    distinct(names)
    project = name({'name':data.get('project')})
    limits=require(('labor','concrete','steel'), ('Труд','Бетон','Арматура'), data)
    rates=[require(('labor','concrete','steel'), ('Труд на партию','Бетон на партию','Арматура на партию'), row)
           for row in items]
    margins=[number(r.get('margin'), 'Маржинальный доход на партию') for r in items]
    minimum=[number(r.get('min'), 'Минимальный выпуск', maximum=100000, integer=True) for r in items]
    if any(not any(rate) for rate in rates):
        raise InputError('Для каждого вида продукции задайте расход хотя бы одного ресурса.')
    resources=[list(column) for column in zip(*rates)]
    def dot(left,right):
        return sum(x*y for x,y in zip(left,right))
    if any(dot(weights,minimum)>c for c,weights in zip(limits,resources)):
        raise InputError('Лимитов недостаточно для минимального выпуска. Проверьте ресурсы и минимумы.')
    upper=[min(int(cap//a) for cap,a in zip(limits,row) if a) for row in rates]
    order=sorted(range(3),key=lambda i:upper[i]-minimum[i])
    first,second,third=order
    if (upper[first]-minimum[first]+1)*(upper[second]-minimum[second]+1)>50_000:
        raise InputError('Слишком много сочетаний партий для интерактивного расчёта. Укрупните партию или уточните нормы расхода.')
    result=None
    for a in range(minimum[first],upper[first]+1):
        for b in range(minimum[second],upper[second]+1):
            remaining=[cap-r[first]*a-r[second]*b for cap,r in zip(limits,resources)]
            if any(rest<r[third]*minimum[third] for rest,r in zip(remaining,resources)):
                continue
            c=min(rest//r[third] for rest,r in zip(remaining,resources) if r[third]) if margins[third] else minimum[third]
            plan=[0,0,0]
            plan[first],plan[second],plan[third]=a,b,c
            score=dot(margins,plan)
            if result is None or score>result[0]:
                result=score,plan
    assert result is not None
    score,plan=result
    usage=[dot(r,plan) for r in resources]
    table=[[n,q,lo,*(x*q for x in rate),margin*q] for n,q,lo,rate,margin in zip(names,plan,minimum,rates,margins)]
    return record(['Продукция','План, партий','Минимум','Труд, чел.-ч','Бетон, м³','Арматура, т','Доход, тыс. руб.'],
                  table,[('Маржинальный доход',score,'тыс. руб.'),('Труд',usage[0],'чел.-ч'),
                         ('Бетон',usage[1],'м³'),('Арматура',usage[2],'т')],
                  f'Заказ: {project}. Перебраны объёмы двух позиций, для третьей определён лучший допустимый объём.')


def repair(data):
    sites=rows(data,4)
    names=[name(row) for row in sites]
    distinct(names)
    budget=number(data.get('budget'),'Ремонтный бюджет')
    types=['Минимальный','Расширенный','Капитальный']
    costs=[[number(r.get(f'cost{i}'),f'Стоимость: {kind}') for i,kind in enumerate(types)] for r in sites]
    gains=[[number(r.get(f'gain{i}'),f'Сокращение простоев: {kind}') for i,kind in enumerate(types)] for r in sites]
    options=[]
    for choice in product(range(3),repeat=4):
        cost=sum(costs[i][j] for i,j in enumerate(choice))
        if cost<=budget:
            gain=sum(gains[i][j] for i,j in enumerate(choice))
            options.append((gain,-cost,choice))
    if not options:
        raise InputError('Ремонтных средств недостаточно для выбора одного пакета на каждом объекте.')
    gain,neg_cost,choice=max(options)
    table=[[n,types[j],costs[i][j],gains[i][j]] for i,(n,j) in enumerate(zip(names,choice))]
    return record(['Объект','Пакет ремонта','Затраты, тыс. руб.','Сокращение простоев, маш.-ч'],table,
                  [('Сокращение простоев',gain,'маш.-ч'),('Распределено',-neg_cost,'тыс. руб.'),
                   ('Остаток бюджета',budget+neg_cost,'тыс. руб.')],
                  f'Проверена 81 комбинация пакетов, допустимых — {len(options)}. При одинаковом эффекте выбирается меньшая стоимость.')


SOLVERS={'ranking':ranking,'portfolio':portfolio,'production':production,'repair':repair}
