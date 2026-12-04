"""Example: a small library system (GI profile). Run from the repository root:
    python3 skills/uml-drawio/scripts/generate.py examples/library.py -o examples/out
"""
from dio import ASSOC, DEP, GEN, Diagram, diagram
from seqdsl import sequence
from actdsl import Act


@diagram
def d_01_use_cases():
    d = Diagram('01_use_cases')
    W, H, STEP, X, AX = 200, 40, 60, 300, 700
    member = [(1, 'Search the catalogue'), (2, 'Borrow a book'), (3, 'Renew a loan')]
    admin = [(4, 'Register a member'), (5, 'Add a book')]
    uc = {}
    for k, (n, lab) in enumerate(member + admin):
        uc[n] = d.usecase(lab, X, 100 + k * STEP, w=W, h=H)
    ymid = 100 + 2 * STEP
    auth = d.usecase('Log in', AX, ymid, w=140, h=H)
    notif = d.usecase('Send a reminder', AX, 100, w=170, h=H)
    d.boundary('Library system', X - W / 2 - 40, 30, AX + 85 + 40 - (X - W / 2 - 40), 4 * STEP + 120)
    mem = d.actor('Member', 40, 80, label_top=True)
    adm = d.actor('Librarian', 40, 100 + 3 * STEP - 20)
    mail = d.actor('Mail\nservice', AX + 220, 80, system=True)
    d.edge(adm, mem, GEN, exit='T', entry='B')
    for n, _ in member:
        d.edge(mem, uc[n], ASSOC, exit=(1, 1 / 3), entry='L')
    for n, _ in admin:
        d.edge(adm, uc[n], ASSOC, exit=(1, 1 / 3), entry='L')
    d.edge(mail, notif, ASSOC, exit=(0, 1 / 3), entry='R')
    for n, _ in member + admin:
        e = d.edge(uc[n], auth, DEP, exit='R')
        d.aname(e, '«include»', side='a', at=0.3, dist=10)
    return d


@diagram
def d_02_ssd_borrow():
    # system sequence: the primary actor and the system only (the mail service is a secondary actor)
    return sequence('02_ssd_borrow', [('M', ':Member', 'actor'), ('S', ':System', 'obj')], [
        ('m', 'M', 'S', 'Ask to borrow a book (ISBN)'), ('act', 'S'),
        ('self', 'S', 'checkAvailability(isbn)'), ('deact', 'S'),
        ('alt', '[a copy is available]'),
        ('self', 'S', 'recordLoan()'),
        ('r', 'S', 'M', 'Loan confirmed, due date'),
        ('else', '[no copy available]'),
        ('r', 'S', 'M', 'Book unavailable'),
        ('end',),
    ], kind='system')


@diagram
def d_03_classes():
    d = Diagram('03_classes')
    m = d.klass('Member', 40, 40, ['name : String', 'email : String'], ['canBorrow() : Boolean'])
    loan = d.klass('Loan', d.right(m) + 160, 40, ['start : Date', 'due : Date'], ['renew() : void'])
    book = d.klass('Book', d.right(loan) + 160, 40, ['isbn : String', 'title : String'])
    y = d.abs[book][1] + 40
    e = d.edge(m, loan, ASSOC, exit=d.side(m, 'R', y), entry=d.side(loan, 'L', y))
    d.end_label(e, 's', '1'); d.end_label(e, 't', '0..*'); d.aname(e, 'makes ▸', side='a')
    e = d.edge(loan, book, ASSOC, exit=d.side(loan, 'R', y), entry=d.side(book, 'L', y))
    d.end_label(e, 's', '0..*'); d.end_label(e, 't', '1'); d.aname(e, 'concerns ▸', side='a')
    return d


@diagram
def d_04_seq_login():
    return sequence('04_seq_login', [('R', ':Member', 'actor'), ('I', ':LoginInterface', 'obj'),
                                     ('C', ':AccountController', 'obj'), ('A', ':Account', 'obj')], [
        ('m', 'R', 'I', 'submitCredentials()'), ('act', 'I'),
        ('m', 'I', 'C', 'login(id, pwd)'), ('act', 'C'),
        ('m', 'C', 'A', 'find(id)'), ('r', 'A', 'C', 'account'), ('self', 'C', 'checkPassword(pwd)'),
        ('alt', '[valid]'), ('r', 'C', 'I', 'session'),
        ('else', '[invalid]'), ('r', 'C', 'I', 'error'), ('end',),
        ('deact', 'C'), ('r', 'I', 'R', 'Home page'), ('deact', 'I'),
    ], kind='technical')


@diagram
def d_05_activity_borrow():
    a = Act('05_activity_borrow', lanes=[('Member', 240), ('System', 300)], cols={'M': 160, 'S': 430})
    a.start('i', 'M', 0)
    a.act('ask', 'Ask for a book', 'M', 1)
    a.act('check', 'Check availability', 'S', 2)
    a.dec('d', 'S', 3)
    a.act('lend', 'Record the loan', 'S', 4)
    a.end('f', 'S', 5)
    a.flow('i', 'ask'); a.flow('ask', 'check', ex='R', en='T'); a.flow('check', 'd')
    a.flow('d', 'lend', g='[available]'); a.flow('lend', 'f')
    a.back('d', 'ask', x=60, g='[else]', ex='L', en='L')
    return a.finish()
