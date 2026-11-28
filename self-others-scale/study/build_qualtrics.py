#!/usr/bin/env python3
"""
Build the Qualtrics surveys for the Self and Others Scale (SOS) validation study.

This file is the single source of truth for every participant-facing text.
Running it writes:

  qualtrics/SOS_validation_T1.qsf   wave 1: import into Qualtrics
  qualtrics/SOS_validation_T2.qsf   wave 2 (about 2 weeks later): retest and prospective outcomes
  qualtrics/sos_question.js         the JavaScript inside the SOS question (readable copy)
  qualtrics/ios_question.js         the JavaScript inside each IOS question (readable copy)
  SURVEY_TEXT.md                    every page as participants see it (for ethics and review)
  preview/SOS_study_preview.html    click-through preview of both waves (no Qualtrics needed)
  codebook.csv                      every exported variable, with scoring information

Usage:  python3 build_qualtrics.py
No dependencies beyond the Python standard library.
"""

import csv
import hashlib
import html
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, '..', 'self-others-scale.js')
OUT = os.path.join(HERE, 'qualtrics')

PROLIFIC_REDIRECT = 'https://app.prolific.com/submissions/complete?cc=REPLACE_WITH_COMPLETION_CODE'

# =============================================================================
# 1. STUDY CONTENT
# =============================================================================

# --- The four relationship categories (quadrant order = SOS presentation order) ---
CATEGORIES = [
    dict(id='partner', quadrant='tl', short='Partner/home',
         group='1. Your partner, or someone you live with',
         has_q='Do you have a partner, or do you live with someone?',
         yes='Yes', no='No (no partner, and I live alone)',
         name_q='Initials or a nickname of the <b>one</b> person in this group you feel closest to '
                '(for example, your partner):',
         phrase='your partner or someone you live with',
         reltype=('Who is <b>{name}</b>?',
                  ['My partner or spouse', 'A family member I live with',
                   'A housemate or flatmate', 'Someone else I live with'])),
    dict(id='friends', quadrant='tr', short='Friend',
         group='2. Your friends',
         has_q='Do you have at least one friend?',
         yes='Yes', no='No',
         name_q='Initials or a nickname of the friend you feel closest to:',
         phrase='your friend',
         reltype=None),
    dict(id='family', quadrant='bl', short='Family',
         group='3. Your family',
         has_q='Apart from anyone you named above, is there a family member you are in contact with?',
         yes='Yes', no='No',
         name_q='Initials or a nickname of the family member you feel closest to:',
         phrase='a member of your family',
         reltype=('Who is <b>{name}</b>?',
                  ['My mother or father', 'My son or daughter', 'My brother or sister',
                   'My grandparent', 'Another relative (including in-laws)'])),
    dict(id='work', quadrant='br', short='Work/other',
         group='4. Work, study, or other parts of your life',
         has_q='Apart from the people named above, is there someone from your work, study, or another '
               'part of your life (for example, a colleague, fellow student, neighbour or team mate)?',
         yes='Yes', no='No',
         name_q='Initials or a nickname of the person in this group you feel closest to:',
         phrase='someone from work or another part of your life',
         reltype=('Where do you know <b>{name}</b> from?',
                  ['Work', 'Study or school', 'Neighbourhood', 'A club, team or association',
                   'A religious community', 'Online', 'Somewhere else'])),
]

# --- SOS instructions: the two randomised wording conditions --------------------
SOS_TEXT = {
    'intro': ('<p>On the next screens you will see a square with a circle in the middle labelled '
              '<b>Self</b>. This circle represents you.</p>'
              '<p>The people you just named will appear one at a time, each as a circle in a corner '
              'of the square.</p>'),
    'sr': {
        'instruction': ('Drag the circle towards Self to show how much you and this person share the '
                        'same thoughts, feelings and view of the world. The closer to Self, the more '
                        'you share. The circles may overlap.'),
    },
    'neutral': {
        'instruction': ('Drag the circle to the place that best pictures you and this person. '
                        'The circles may overlap.'),
    },
    'prompt': 'Think of {name} ({phrase}).',
    'counter': 'Person {n} of {total}',
    'start': 'Start',
    'loading': 'Loading the task… If nothing appears after a few seconds, please reload the page.',
}

# --- Generalized Shared Reality (SR-G; Rossignac-Milon et al., 2021) -------------
# !!! The exact item wording could not be verified from this build environment.
# !!! Paste the cross-situational items for an existing relationship partner from
# !!! Rossignac-Milon, Bolger, Zee, Boothby & Higgins (2021), JPSP 120(4), Appendix A,
# !!! or from the Measuring Shared Reality page of the Rossignac-Milon lab.
# !!! Check the number of items, the stem and the response anchors as well.
# (Item fragments that appeared in search summaries, UNVERIFIED: "We typically share the same
#  thoughts and feelings about things", "We often anticipate what the other is about to say",
#  "We frequently think of things at the exact same time".)
SRG_ITEMS = [
    '[SR-G item %d: paste the exact wording from Rossignac-Milon et al. (2021), Appendix A]' % i
    for i in range(1, 9)
]
SRG_STEM = ('The following statements are about you and <b>{name}</b> ({phrase}). '
            'How much do you agree with each statement?')
SRG_ANSWERS = [('Strongly disagree', 1), ('Disagree', 2), ('Somewhat disagree', 3),
               ('Neither agree nor disagree', 4), ('Somewhat agree', 5), ('Agree', 6),
               ('Strongly agree', 7)]

# --- Per-person questions ----------------------------------------------------
IOS_Q = ('Which picture best describes your relationship with <b>{name}</b>? '
         'Click a picture, or the number below it.')
CONTACT_Q = 'How often are you in contact with <b>{name}</b> (in person, by phone, or online)?'
CONTACT_CHOICES = [('Every day', 6), ('Several times a week', 5), ('About once a week', 4),
                   ('Several times a month', 3), ('About once a month', 2),
                   ('Less than once a month', 1)]
KNOWN_Q = 'How long have you known <b>{name}</b>?'
KNOWN_CHOICES = [('Less than 1 year', 1), ('1–2 years', 2), ('3–5 years', 3),
                 ('6–10 years', 4), ('More than 10 years', 5)]
SAME_Q = ('Is <b>{name}</b> the same person you named for this group in the first survey '
          '(about two weeks ago)?')
SAME_CHOICES = [('Yes', 1), ('No', 2), ('Not sure', 3)]

# --- Outcome questionnaires --------------------------------------------------------
AGREE7 = [('Strongly disagree', 1), ('Disagree', 2), ('Slightly disagree', 3),
          ('Neither agree nor disagree', 4), ('Slightly agree', 5), ('Agree', 6),
          ('Strongly agree', 7)]

SCALES = [
    dict(tag='who5', name='WHO-5 Well-Being Index', source='Topp et al. (2015); WHO (1998)',
         stem=('Please indicate for each of the five statements which is closest to how you have '
               'been feeling over the <b>last two weeks</b>.'),
         items=['I have felt cheerful and in good spirits.',
                'I have felt calm and relaxed.',
                'I have felt active and vigorous.',
                'I woke up feeling fresh and rested.',
                'My daily life has been filled with things that interest me.'],
         answers=[('All of the time', 5), ('Most of the time', 4), ('More than half of the time', 3),
                  ('Less than half of the time', 2), ('Some of the time', 1), ('At no time', 0)],
         scoring='Sum of items (0–25) × 4 = 0–100; higher = better well-being'),
    dict(tag='swls', name='Satisfaction With Life Scale', source='Diener et al. (1985)',
         stem=('Below are five statements that you may agree or disagree with. '
               'Please indicate your agreement with each statement.'),
         items=['In most ways my life is close to my ideal.',
                'The conditions of my life are excellent.',
                'I am satisfied with my life.',
                'So far I have gotten the important things I want in life.',
                'If I could live my life over, I would change almost nothing.'],
         answers=AGREE7,
         attention=(3, 'To show that you are reading carefully, please select "Slightly disagree" '
                       'for this statement.', 3),
         scoring='Sum (5–35); higher = more satisfied'),
    dict(tag='ucla3', name='UCLA 3-item Loneliness Scale', source='Hughes et al. (2004)',
         stem=('The next questions are about how you feel about different aspects of your life. '
               'For each one, please indicate how often you feel that way.'),
         items=['How often do you feel that you lack companionship?',
                'How often do you feel left out?',
                'How often do you feel isolated from others?'],
         answers=[('Hardly ever', 1), ('Some of the time', 2), ('Often', 3)],
         scoring='Sum (3–9); higher = lonelier'),
    dict(tag='mlqp', name='Meaning in Life Questionnaire, Presence subscale', source='Steger et al. (2006)',
         stem=('Please take a moment to think about what makes your life feel important to you. '
               'Please respond to the following statements as truthfully and accurately as you can.'),
         items=["I understand my life's meaning.",
                'My life has a clear sense of purpose.',
                'I have a good sense of what makes my life meaningful.',
                'I have discovered a satisfying life purpose.',
                'My life has no clear purpose.'],
         reverse=[5],
         answers=[('Absolutely untrue', 1), ('Mostly untrue', 2), ('Somewhat untrue', 3),
                  ("Can't say true or false", 4), ('Somewhat true', 5), ('Mostly true', 6),
                  ('Absolutely true', 7)],
         scoring='Mean (1–7), item 5 reverse-scored (8 − x); higher = more meaning'),
    dict(tag='mspss', name='Multidimensional Scale of Perceived Social Support', source='Zimet et al. (1988)',
         stem='Please indicate how you feel about each statement.',
         items=['There is a special person who is around when I am in need.',
                'There is a special person with whom I can share my joys and sorrows.',
                'My family really tries to help me.',
                'I get the emotional help and support I need from my family.',
                'I have a special person who is a real source of comfort to me.',
                'My friends really try to help me.',
                'I can count on my friends when things go wrong.',
                'I can talk about my problems with my family.',
                'I have friends with whom I can share my joys and sorrows.',
                'There is a special person in my life who cares about my feelings.',
                'My family is willing to help me make decisions.',
                'I can talk about my problems with my friends.'],
         answers=[('Very strongly disagree', 1), ('Strongly disagree', 2), ('Mildly disagree', 3),
                  ('Neutral', 4), ('Mildly agree', 5), ('Strongly agree', 6),
                  ('Very strongly agree', 7)],
         attention=(7, 'Please select "Mildly agree" for this statement.', 5),
         scoring=('Means (1–7): significant other = items 1, 2, 5, 10; family = 3, 4, 8, 11; '
                  'friends = 6, 7, 9, 12; total = all 12')),
    dict(tag='phq4', name='Patient Health Questionnaire-4', source='Kroenke et al. (2009)',
         stem='Over the <b>last 2 weeks</b>, how often have you been bothered by the following problems?',
         items=['Feeling nervous, anxious or on edge',
                'Not being able to stop or control worrying',
                'Little interest or pleasure in doing things',
                'Feeling down, depressed, or hopeless'],
         answers=[('Not at all', 0), ('Several days', 1), ('More than half the days', 2),
                  ('Nearly every day', 3)],
         scoring='Sum (0–12); anxiety = items 1–2, depression = items 3–4 (0–6 each); higher = more distress'),
    dict(tag='cmq', name='Conspiracy Mentality Questionnaire', source='Bruder et al. (2013)',
         stem='How likely do you think it is that…',
         items=['… many very important things happen in the world, which the public is never informed about.',
                '… politicians usually do not tell us the true motives for their decisions.',
                '… government agencies closely monitor all citizens.',
                '… events which superficially seem to lack a connection are often the result of secret activities.',
                '… there are secret organizations that greatly influence political decisions.'],
         answers=[('0%<br>certainly not', 0), ('10%', 1), ('20%', 2), ('30%', 3), ('40%', 4),
                  ('50%<br>undecided', 5), ('60%', 6), ('70%', 7), ('80%', 8), ('90%', 9),
                  ('100%<br>certain', 10)],
         scoring='Mean (0–10; × 10 = % likelihood); higher = stronger conspiracy mentality'),
]

# --- Consent and debrief (fill in the [brackets]) ---------------------------------
CONSENT_T1 = """<h3>Information about this study</h3>
<p><b>Title:</b> [Study title]<br><b>Researcher:</b> [Name, institution, contact e-mail]<br>
<b>Ethics approval:</b> [Committee, approval number]</p>
<p><b>What is this study about?</b> We are testing a new way of asking how people experience their
relationships with the people closest to them.</p>
<p><b>What will I do?</b> You will name (by initials or a nickname only) up to four people you feel close to,
place them in a picture, and answer questions about them and about yourself, including your mood and your
views on society. This takes about 15 minutes. In about two weeks we may invite you, via Prolific, to a
shorter follow-up survey (about 10 minutes).</p>
<p><b>Do I have to take part?</b> No. Taking part is voluntary. You can stop at any time by closing this
window and returning the study on Prolific, without giving a reason.</p>
<p><b>What happens to my data?</b> Your answers are stored securely and analysed without your name.
Please do <b>not</b> enter anyone's full name. Your Prolific ID is used only to pay you and to link the two
surveys; it is removed before the data are shared. Anonymised data may be published in an open research
repository.</p>
<p><b>Some questions are about your mood.</b> If you feel distressed, please contact [support resource,
e.g. a local helpline] or your doctor.</p>"""

CONSENT_T2 = """<h3>Follow-up survey</h3>
<p>Thank you for taking part in the first survey of this study ([Study title], [Researcher, institution]).
This follow-up takes about 10 minutes and contains questions similar to those in the first survey.</p>
<p>Taking part is voluntary; you can stop at any time by closing this window and returning the study on
Prolific. Your data are handled as described in the first survey ([contact e-mail]).</p>"""

DEBRIEF = """<p><b>Thank you!</b> This study tests the <i>Self and Others Scale</i>, a new picture-based
measure of <i>shared reality</i>: the feeling of sharing thoughts, feelings and views of the world with
other people. We compare it with established questionnaires to find out whether it measures what it is
meant to measure. Half of the participants received a different instruction for the picture task, so that
we can compare the two versions.</p>
<p>If any question upset you, please contact [support resource]. For questions about the study, contact
[contact e-mail]. Click <b>Next</b> to return to Prolific.</p>"""

# =============================================================================
# 2. QUESTION BUILDERS
# =============================================================================


def strip_html(s):
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(re.sub(r'\s+', ' ', s)).strip()


def db(tag, text):
    return dict(kind='DB', tag=tag, text=text)


def mc(tag, text, choices, horizontal=False, multi=False, force=True, text_entry=(), exclusive=(),
       show_if=None, js=None, label=None):
    """choices: list of (label, recode value)."""
    return dict(kind='MC', tag=tag, text=text, choices=choices, horizontal=horizontal, multi=multi,
                force=force, text_entry=set(text_entry), exclusive=set(exclusive), show_if=show_if,
                js=js, label=label)


def te(tag, text, force=True, multiline=False, show_if=None, js=None, label=None):
    return dict(kind='TE', tag=tag, text=text, force=force, multiline=multiline, show_if=show_if,
                js=js, label=label)


def matrix(tag, text, items, answers, force=True, show_if=None, item_tags=None, attention=None,
           label=None, reverse=()):
    """items: list of statements; attention: (position, text, expected value) or None."""
    return dict(kind='Matrix', tag=tag, text=text, items=items, answers=answers, force=force,
                show_if=show_if, item_tags=item_tags, attention=attention, label=label,
                reverse=set(reverse))


# show_if = ('tag of a yes/no MC question', choice number, in_page)


# =============================================================================
# 3. SURVEY STRUCTURE (a list of pages; every page becomes one Qualtrics block)
# =============================================================================

def pipe_name(c):
    return '{name:%s}' % c['id']


def build_pages(wave):
    pages = []
    add = lambda name, *qs: pages.append(dict(name=name, questions=list(qs)))

    # --- consent ---
    add('Consent',
        db('consent_info', CONSENT_T1 if wave == 1 else CONSENT_T2),
        mc('consent', 'Do you agree to take part?',
           [('I have read the information above and agree to take part.', 1)],
           label='Consent'))

    # --- name generator ---
    ng_intro = ('<p>In this study we ask about <b>up to four people</b> in your life: the one person you feel '
                'closest to in each of four groups.</p>'
                '<p>Please write down only their <b>initials or a nickname</b> (not their full name). '
                'You will see these initials later in the survey.</p>'
                '<p>Please name <b>four different people</b>. If someone fits in two groups (for example, '
                'a parent you live with), name them only once, in the first group that fits, and think of '
                'someone else for the other group.</p>')
    if wave == 2:
        ng_intro += ('<p>As in the first survey, think of the person you feel closest to <b>now</b> in each '
                     'group. This may or may not be the same person as last time.</p>')
    qs = [db('ng_intro', ng_intro)]
    for c in CATEGORIES:
        qs.append(mc('has_' + c['id'], '<b>%s</b><br>%s' % (c['group'], c['has_q']),
                     [(c['yes'], 1), (c['no'], 2)], label='Has a person: ' + c['id']))
        qs.append(te('name_' + c['id'], c['name_q'], show_if=('has_' + c['id'], 1, True),
                     label='Initials/nickname: ' + c['id']))
        if wave == 2:
            qs.append(mc('same_' + c['id'], SAME_Q.replace('{name}', pipe_name(c)), SAME_CHOICES,
                         show_if=('has_' + c['id'], 1, True), label='Same person as T1: ' + c['id']))
    add('People', *qs)

    # --- the Self and Others Scale ---
    add('SOS', te('sos_json', '{SOS_HTML}', force=False, js='SOS', label='SOS raw data (JSON)'))

    # --- per-person questions ---
    for c in CATEGORIES:
        show = ('has_' + c['id'], 1, False)
        name = pipe_name(c)
        add('SRG_' + c['id'],
            matrix('srg_' + c['id'], SRG_STEM.replace('{name}', name).replace('{phrase}', c['phrase']),
                   SRG_ITEMS, SRG_ANSWERS, show_if=show, label='SR-G: ' + c['id']))
        qs = [mc('ios_' + c['id'], IOS_Q.replace('{name}', name) + '<div class="ios-figure"></div>',
                 [(str(i), i) for i in range(1, 8)], horizontal=True, show_if=show, js='IOS',
                 label='IOS: ' + c['id'])]
        if wave == 1:
            qs.append(mc('contact_' + c['id'], CONTACT_Q.replace('{name}', name), CONTACT_CHOICES,
                         show_if=show, label='Contact frequency: ' + c['id']))
            qs.append(mc('known_' + c['id'], KNOWN_Q.replace('{name}', name), KNOWN_CHOICES,
                         show_if=show, label='Known for: ' + c['id']))
            if c['reltype']:
                text, opts = c['reltype']
                qs.append(mc('reltype_' + c['id'], text.replace('{name}', name),
                             [(o, i + 1) for i, o in enumerate(opts)], show_if=show,
                             label='Relationship type: ' + c['id']))
        add('IOS_' + c['id'], *qs)

    # --- outcome questionnaires ---
    for s in SCALES:
        items, tags = list(s['items']), ['%s_%d' % (s['tag'], i + 1) for i in range(len(s['items']))]
        att = s.get('attention')
        if att:
            pos, text, expected = att
            items.insert(pos, text)
            tags.insert(pos, s['tag'] + '_attn')
        add(s['tag'].upper(),
            matrix(s['tag'], s['stem'], items, s['answers'], item_tags=tags,
                   attention=(tags.index(s['tag'] + '_attn'), expected) if att else None,
                   label=s['name'], reverse=['%s_%d' % (s['tag'], r) for r in s.get('reverse', [])]))

    # --- demographics (wave 1 only) ---
    if wave == 1:
        add('Demographics',
            te('dem_age', 'How old are you (in years)?', label='Age'),
            mc('dem_gender', 'What is your gender?',
               [('Woman', 1), ('Man', 2), ('Non-binary', 3), ('Prefer to self-describe:', 4),
                ('Prefer not to say', 5)], text_entry=[4], label='Gender'),
            te('dem_country', 'In which country do you currently live?', label='Country of residence'),
            mc('dem_edu', 'What is the highest level of education you have completed?',
               [('No formal qualifications', 1), ('Secondary school (e.g. GCSE, high school diploma)', 2),
                ('Vocational or technical qualification', 3), ('Some university, no degree', 4),
                ("Bachelor's degree", 5), ("Master's degree", 6), ('Doctorate', 7),
                ('Prefer not to say', 8)], label='Education'),
            mc('dem_work', 'What is your main current activity?',
               [('Working full-time', 1), ('Working part-time', 2), ('Self-employed', 3),
                ('Student', 4), ('Unemployed or looking for work', 5), ('Retired', 6),
                ('Looking after home or family', 7), ('Unable to work', 8), ('Other', 9),
                ('Prefer not to say', 10)], label='Employment'),
            mc('dem_relstatus', 'What is your relationship status?',
               [('Single', 1), ('In a relationship, not living together', 2),
                ('In a relationship, living together', 3), ('Married or civil partnership', 4),
                ('Separated or divorced', 5), ('Widowed', 6), ('Prefer not to say', 7)],
               label='Relationship status'),
            mc('dem_living', 'Who do you live with? (Select all that apply.)',
               [('I live alone', 1), ('Partner or spouse', 2), ('My children', 3),
                ('My parents', 4), ('Other family members', 5), ('Housemates or flatmates', 6),
                ('Other', 7)], multi=True, exclusive=[1], label='Living situation'),
            mc('dem_household', 'How many people live in your household, including yourself?',
               [('1', 1), ('2', 2), ('3', 3), ('4', 4), ('5', 5), ('6 or more', 6)],
               horizontal=True, label='Household size'),
            mc('dem_politics', 'In politics people sometimes talk of "left" and "right". '
               'Where would you place yourself?',
               [('1<br>Left', 1), ('2', 2), ('3', 3), ('4', 4), ('5', 5), ('6', 6), ('7<br>Right', 7),
                ("Don't know / prefer not to say", 8)], horizontal=True, label='Political orientation'))

    # --- end ---
    add('End',
        mc('serious', 'Did you answer this survey attentively and honestly? Your answer does <b>not</b> '
           'affect your payment; it only helps us to decide which data to analyse.',
           [('Yes, please use my data', 1), ('No, please do not use my data', 2)], label='Seriousness check'),
        te('comments', 'Do you have any comments about this survey? (optional)', force=False,
           multiline=True, label='Comments'),
        db('debrief', DEBRIEF))
    return pages


# =============================================================================
# 4. JAVASCRIPT FOR THE SOS AND IOS QUESTIONS
# =============================================================================

def sos_question_js():
    lib = open(LIB, encoding='utf-8').read()
    cats = [dict(id=c['id'], quadrant=c['quadrant'], short=c['short'], phrase=c['phrase'])
            for c in CATEGORIES]
    text = {k: SOS_TEXT[k] for k in ('intro', 'prompt', 'counter', 'start')}
    text['sr'] = SOS_TEXT['sr']['instruction']
    text['neutral'] = SOS_TEXT['neutral']['instruction']
    return (
        '/* Self and Others Scale: Qualtrics question JavaScript.\n'
        ' * Generated by study/build_qualtrics.py (edit the texts there, then rebuild).\n'
        ' * Part 1: the SOS library. Part 2: the Qualtrics glue code. */\n\n'
        + lib + '\n\n' + SOS_GLUE_JS
        .replace('%CATS%', json.dumps(cats, ensure_ascii=False))
        .replace('%TEXT%', json.dumps(text, ensure_ascii=False)))


SOS_GLUE_JS = r"""
Qualtrics.SurveyEngine.addOnload(function () {
  var q = this;
  var box = q.getQuestionContainer();
  var CATS = %CATS%;
  var TEXT = %TEXT%;

  // The answer box of this text-entry question receives the full data as JSON (backup copy).
  var input = box.querySelector('input[type="text"], textarea');
  if (input) input.style.display = 'none';
  try { q.hideNextButton(); } catch (e) { /* layout without this API */ }

  function get(key) {
    var el = box.querySelector('[data-sos="' + key + '"]');
    return el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  }
  function fmt(s, v) { return String(s).replace(/\{(\w+)\}/g, function (m, k) { return k in v ? v[k] : m; }); }
  function setED(k, v) {
    v = v == null ? '' : String(v);
    try { Qualtrics.SurveyEngine.setEmbeddedData(k, v); } catch (e) { /* not available */ }
    try { if (Qualtrics.SurveyEngine.setJSEmbeddedData) Qualtrics.SurveyEngine.setJSEmbeddedData(k, v); } catch (e) { /* not available */ }
  }
  function setInput(v) {
    if (!input) return;
    var proto = input.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    var d = Object.getOwnPropertyDescriptor(proto, 'value');
    if (d && d.set) d.set.call(input, v); else input.value = v;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function proceed(json) {
    setInput(json);
    try { q.showNextButton(); } catch (e) { /* ignore */ }
    setTimeout(function () { try { q.clickNextButton(); } catch (e) { /* participant clicks Next */ } }, 60);
  }

  var wording = get('wording') === 'neutral' ? 'neutral' : 'sr';
  var present = [], absent = [];
  CATS.forEach(function (c) {
    if (get('has_' + c.id) !== '1') { absent.push(c.id); return; }
    var name = get('name_' + c.id).slice(0, 12) || 'this person';
    present.push({ id: c.id, quadrant: c.quadrant, label: [name, c.short],
                   prompt: fmt(TEXT.prompt, { name: name, phrase: c.phrase }) });
  });
  setED('SOS_wording_shown', wording);
  setED('SOS_n_persons', present.length);

  var mount = box.querySelector('.sos-mount');
  var loading = box.querySelector('.sos-loading');
  if (loading) loading.style.display = 'none';

  if (!present.length || !mount || !window.SelfOthersScale) {
    var status = !present.length ? 'no_persons' : 'error_no_mount';
    setED('SOS_status', status);
    proceed(JSON.stringify({ status: status }));
    return;
  }

  // Intro screen with the condition-specific instruction, then the four steps.
  var intro = document.createElement('div');
  intro.className = 'sos-root';
  intro.innerHTML = '<div style="text-align:left">' + TEXT.intro + '<p>' + TEXT[wording] + '</p></div>' +
    '<p style="margin-top:20px"><button type="button" class="sos-btn">' + TEXT.start + '</button></p>';
  mount.appendChild(intro);
  intro.querySelector('button').addEventListener('click', function () {
    mount.removeChild(intro);
    SelfOthersScale.create(mount, {
      categories: present,
      order: 'fixed',
      allowNotApplicable: false,
      showPrevious: true,
      allowBack: true,
      requireMove: true,
      text: { instruction: TEXT[wording], counter: TEXT.counter },
      onComplete: function (data) {
        data.wording = wording;
        data.absent = absent;
        data.wave = get('wave');
        var flat = SelfOthersScale.toFlat(data);
        absent.forEach(function (id) { flat['SOS_' + id + '_na'] = 1; });
        flat.SOS_n_na = absent.length;
        Object.keys(flat).forEach(function (k) { setED(k, flat[k]); });
        setED('SOS_status', 'complete');
        proceed(JSON.stringify(data));
      }
    });
  });
});
"""

# IOS: overlap proportions of the 7 pictures (equal circles). Picture 1 = separate, 2 = touching.
IOS_OVERLAP = [None, 0.0, 0.10, 0.25, 0.40, 0.55, 0.70]


def _overlap(d):
    if d >= 2:
        return 0.0
    return (2 * math.acos(d / 2) - (d / 2) * math.sqrt(4 - d * d)) / math.pi


def ios_distances():
    """Centre-to-centre distances (in radii) giving the target overlaps."""
    out = []
    for p in IOS_OVERLAP:
        if p is None:
            out.append(2.3)
            continue
        lo, hi = 0.0, 2.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if _overlap(mid) > p:
                lo = mid
            else:
                hi = mid
        out.append(round((lo + hi) / 2, 4))
    return out


IOS_JS = r"""/* IOS-style picture for this question (Aron, Aron & Smollan, 1992; redrawn with equal circles).
 * Generated by study/build_qualtrics.py. Clicking a picture selects the matching number below. */
Qualtrics.SurveyEngine.addOnload(function () {
  var q = this;
  var mount = q.getQuestionContainer().querySelector('.ios-figure');
  if (!mount) return;
  var D = %DIST%;            // centre distances in radii, pictures 1..7
  var NS = 'http://www.w3.org/2000/svg', r = 17, W = 92, H = 54;
  mount.style.cssText = 'display:flex;flex-wrap:wrap;justify-content:center;gap:8px 4px;margin:14px 0 4px';
  D.forEach(function (d, i) {
    var cell = document.createElement('div');
    cell.style.cssText = 'width:' + W + 'px;text-align:center;cursor:pointer;font:13px system-ui,sans-serif;color:#000';
    var svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.setAttribute('width', W); svg.setAttribute('height', H);
    var cx = W / 2, cy = r + 2, h = d * r / 2;
    // Circles, then labels underneath: "Self" ends at the left centre, "Other" starts at the right centre,
    // so the labels never overlap, however much the circles do.
    [[cx - h, 'Self', 'end', 2], [cx + h, 'Other', 'start', -2]].forEach(function (c) {
      var circle = document.createElementNS(NS, 'circle');
      circle.setAttribute('cx', c[0]); circle.setAttribute('cy', cy); circle.setAttribute('r', r);
      circle.setAttribute('fill', 'none'); circle.setAttribute('stroke', '#000'); circle.setAttribute('stroke-width', '1.5');
      svg.appendChild(circle);
      var t = document.createElementNS(NS, 'text');
      t.setAttribute('x', c[0] + c[3]); t.setAttribute('y', cy + r + 13);
      t.setAttribute('text-anchor', c[2]); t.setAttribute('font-size', '10'); t.setAttribute('fill', '#000');
      t.textContent = c[1];
      svg.appendChild(t);
    });
    cell.appendChild(svg);
    var n = document.createElement('div'); n.textContent = String(i + 1); cell.appendChild(n);
    cell.addEventListener('click', function () { try { q.setChoiceValue(i + 1, true); } catch (e) { /* use the numbers */ } });
    mount.appendChild(cell);
  });
});
"""


def ios_question_js():
    return IOS_JS.replace('%DIST%', json.dumps(ios_distances()))


# =============================================================================
# 5. QSF WRITER
# =============================================================================

def make_id(prefix, *parts, n=15):
    h = hashlib.sha256('|'.join(map(str, parts)).encode()).hexdigest()
    alphabet = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'
    num, s = int(h, 16), ''
    while len(s) < n:
        num, i = divmod(num, 62)
        s += alphabet[i]
    return prefix + s


def sos_fields():
    per = ['', '_na', '_distance', '_overlap', '_x', '_y', '_position', '_rt', '_first_touch',
           '_drags', '_keys', '_visits', '_input']
    f = ['SOS_%s%s' % (c['id'], p) for c in CATEGORIES for p in per]
    f += ['SOS_mean', 'SOS_n_na', 'SOS_order', 'SOS_square_px', 'SOS_duration', 'SOS_version',
          'SOS_status', 'SOS_wording_shown', 'SOS_n_persons']
    return f


class QSF:
    def __init__(self, wave):
        self.wave = wave
        self.sid = make_id('SV_', 'sos-validation', wave)
        self.pages = build_pages(wave)
        self.qid = {}          # tag -> QID
        n = 0
        for p in self.pages:
            for q in p['questions']:
                n += 1
                q['qid'] = 'QID%d' % n
                self.qid[q['tag']] = q['qid']
        self.flow_n = 0

    # -- piping --------------------------------------------------------------
    def resolve(self, s):
        def name(m):
            return '${q://%s/ChoiceTextEntryValue}' % self.qid['name_' + m.group(1)]
        s = re.sub(r'\{name:(\w+)\}', name, s)
        if '{SOS_HTML}' in s:
            spans = ''.join(
                '<span data-sos="has_%s">${q://%s/SelectedChoicesRecode}</span>'
                '<span data-sos="name_%s">${q://%s/ChoiceTextEntryValue}</span>'
                % (c['id'], self.qid['has_' + c['id']], c['id'], self.qid['name_' + c['id']])
                for c in CATEGORIES)
            spans += '<span data-sos="wording">${e://Field/SOS_wording}</span>'
            spans += '<span data-sos="wave">${e://Field/wave}</span>'
            s = s.replace('{SOS_HTML}',
                          '<div style="display:none" aria-hidden="true">%s</div>'
                          '<div class="sos-loading">%s</div><div class="sos-mount"></div>'
                          % (spans, SOS_TEXT['loading']))
        return s

    def display_logic(self, show_if):
        tag, choice, in_page = show_if
        qid = self.qid[tag]
        loc = 'q://%s/SelectableChoice/%d' % (qid, choice)
        return {'0': {'0': {'LogicType': 'Question', 'QuestionID': qid, 'QuestionIsInLoop': 'no',
                            'ChoiceLocator': loc, 'Operator': 'Selected', 'QuestionIDFromLocator': qid,
                            'LeftOperand': loc, 'Type': 'Expression',
                            'Description': '<span class="ConjDesc">If</span> <span class="QuestionDesc">%s</span> '
                                           '<span class="LeftOpDesc">choice %d</span> Is <span class="OpDesc">Selected</span> '
                                           % (html.escape(tag), choice)},
                      'Type': 'If'},
                'Type': 'BooleanExpression', 'inPage': bool(in_page)}

    # -- questions -----------------------------------------------------------
    def question(self, q):
        text = self.resolve(q['text'])
        plain = strip_html(re.sub(r'\$\{[^}]+\}', '…', text))[:200] or q['tag']
        if q.get('js') == 'SOS':
            plain = 'Self and Others Scale (picture task)'
        force = 'ON' if q.get('force') else 'OFF'
        p = {'QuestionText': text, 'DataExportTag': q['tag'], 'QuestionDescription': plain,
             'Configuration': {'QuestionDescriptionOption': 'UseText'},
             'Validation': {'Settings': {'ForceResponse': force, 'ForceResponseType': 'ON', 'Type': 'None'}},
             'GradingData': [], 'Language': [], 'DefaultChoices': False, 'QuestionID': q['qid']}
        k = q['kind']
        if k == 'DB':
            p.update(QuestionType='DB', Selector='TB', ChoiceOrder=[])
            p['Validation'] = {'Settings': {'Type': 'None'}}
        elif k == 'TE':
            p.update(QuestionType='TE', Selector='ML' if q['multiline'] else 'SL')
        elif k == 'MC':
            choices = {}
            for i, (lab, _) in enumerate(q['choices'], 1):
                ch = {'Display': lab}
                if i in q['text_entry']:
                    ch['TextEntry'] = 'true'
                if i in q['exclusive']:
                    ch['ExclusiveAnswer'] = True
                choices[str(i)] = ch
            sel = 'MAVR' if q['multi'] else ('SAHR' if q['horizontal'] else 'SAVR')
            p.update(QuestionType='MC', Selector=sel, SubSelector='TX', Choices=choices,
                     ChoiceOrder=list(range(1, len(q['choices']) + 1)),
                     RecodeValues={str(i): str(v) for i, (_, v) in enumerate(q['choices'], 1)},
                     NextChoiceId=len(q['choices']) + 1, NextAnswerId=1)
        elif k == 'Matrix':
            tags = q['item_tags'] or ['%s_%d' % (q['tag'], i + 1) for i in range(len(q['items']))]
            p.update(QuestionType='Matrix', Selector='Likert', SubSelector='SingleAnswer',
                     Configuration={'QuestionDescriptionOption': 'UseText', 'TextPosition': 'inline',
                                    'ChoiceColumnWidth': 32, 'RepeatHeaders': 'none', 'WhiteSpace': 'OFF',
                                    'MobileFirst': True},
                     Choices={str(i + 1): {'Display': it} for i, it in enumerate(q['items'])},
                     ChoiceOrder=[str(i + 1) for i in range(len(q['items']))],
                     Answers={str(i + 1): {'Display': a} for i, (a, _) in enumerate(q['answers'])},
                     AnswerOrder=[i + 1 for i in range(len(q['answers']))],
                     RecodeValues={str(i + 1): str(v) for i, (_, v) in enumerate(q['answers'])},
                     ChoiceDataExportTags={str(i + 1): t for i, t in enumerate(tags)},
                     NextChoiceId=len(q['items']) + 1, NextAnswerId=len(q['answers']) + 1)
        if q.get('show_if'):
            p['DisplayLogic'] = self.display_logic(q['show_if'])
        if q.get('js') == 'SOS':
            p['QuestionJS'] = sos_question_js()
        elif q.get('js') == 'IOS':
            p['QuestionJS'] = ios_question_js()
        return {'SurveyID': self.sid, 'Element': 'SQ', 'PrimaryAttribute': q['qid'],
                'SecondaryAttribute': plain[:100], 'TertiaryAttribute': None, 'Payload': p}

    # -- flow ----------------------------------------------------------------
    def fid(self):
        self.flow_n += 1
        return 'FL_%d' % self.flow_n

    @staticmethod
    def ed(field, value=None):
        e = {'Description': field, 'Type': 'Recipient' if value is None else 'Custom', 'Field': field,
             'VariableType': 'String', 'DataVisibility': [], 'AnalyzeText': False}
        if value is not None:
            e['Value'] = value
        return e

    def build(self):
        blocks, flow = [], []
        root = self.fid()
        url_fields = ['PROLIFIC_PID', 'STUDY_ID', 'SESSION_ID']
        if self.wave == 2:
            url_fields.append('SOS_wording')  # pass &SOS_wording=sr or =neutral in the T2 study URL
        flow.append({'Type': 'EmbeddedData', 'FlowID': self.fid(),
                     'EmbeddedData': [self.ed(f) for f in url_fields] + [self.ed('wave', str(self.wave))]
                     + [self.ed(f) for f in sos_fields()]})
        if self.wave == 1:
            flow.append({'Type': 'Randomizer', 'FlowID': self.fid(), 'SubSet': 1, 'EvenPresentation': True,
                         'Flow': [{'Type': 'EmbeddedData', 'FlowID': self.fid(),
                                   'EmbeddedData': [self.ed('SOS_wording', w)]} for w in ('sr', 'neutral')]})
        for i, p in enumerate(self.pages):
            bid = make_id('BL_', self.wave, p['name'])
            blocks.append({'Type': 'Default' if i == 0 else 'Standard', 'Description': p['name'], 'ID': bid,
                           'BlockElements': [{'Type': 'Question', 'QuestionID': q['qid']} for q in p['questions']]})
            flow.append({'ID': bid, 'Type': 'Block', 'FlowID': self.fid()})
        blocks.append({'Type': 'Trash', 'Description': 'Trash / Unused Questions',
                       'ID': make_id('BL_', self.wave, 'trash'), 'BlockElements': []})

        questions = [self.question(q) for p in self.pages for q in p['questions']]
        rs = make_id('RS_', self.wave, 'rs')
        name = 'SOS validation study – wave %d' % self.wave
        survey = {
            'SurveyEntry': {
                'SurveyID': self.sid, 'SurveyName': name, 'SurveyDescription': None,
                'SurveyOwnerID': 'UR_imported', 'SurveyBrandID': '', 'DivisionID': None,
                'SurveyLanguage': 'EN', 'SurveyActiveResponseSet': rs, 'SurveyStatus': 'Inactive',
                'SurveyStartDate': '0000-00-00 00:00:00', 'SurveyExpirationDate': '0000-00-00 00:00:00',
                'SurveyCreationDate': '2026-11-28 12:00:00', 'CreatorID': 'UR_imported',
                'LastModified': '2026-11-28 12:00:00', 'LastAccessed': '0000-00-00 00:00:00',
                'LastActivated': '0000-00-00 00:00:00', 'Deleted': None},
            'SurveyElements': [
                {'SurveyID': self.sid, 'Element': 'BL', 'PrimaryAttribute': 'Survey Blocks',
                 'SecondaryAttribute': None, 'TertiaryAttribute': None, 'Payload': blocks},
                {'SurveyID': self.sid, 'Element': 'FL', 'PrimaryAttribute': 'Survey Flow',
                 'SecondaryAttribute': None, 'TertiaryAttribute': None,
                 'Payload': {'Flow': flow, 'Properties': {'Count': self.flow_n}, 'FlowID': root, 'Type': 'Root'}},
                {'SurveyID': self.sid, 'Element': 'SO', 'PrimaryAttribute': 'Survey Options',
                 'SecondaryAttribute': None, 'TertiaryAttribute': None,
                 'Payload': {'BackButton': 'false', 'SaveAndContinue': 'true', 'SurveyProtection': 'PublicSurvey',
                             'BallotBoxStuffingPrevention': 'false', 'NoIndex': 'Yes',
                             'SecureResponseFiles': 'true', 'SurveyExpiration': 'None',
                             'SurveyTermination': 'Redirect', 'EOSRedirectURL': PROLIFIC_REDIRECT,
                             'Header': '', 'Footer': '', 'ProgressBarDisplay': 'None',
                             'PartialData': '+1 week', 'ValidationMessage': '',
                             'PreviousButton': ' ← ', 'NextButton': ' → ', 'NewScoring': 1}},
                {'SurveyID': self.sid, 'Element': 'SCO', 'PrimaryAttribute': 'Scoring',
                 'SecondaryAttribute': None, 'TertiaryAttribute': None,
                 'Payload': {'ScoringCategories': [], 'ScoringCategoryGroups': [],
                             'ScoringSummaryCategory': None, 'ScoringSummaryAfterQuestions': 0,
                             'ScoringSummaryAfterSurvey': 0, 'DefaultScoringCategory': None,
                             'AutoScoringCategory': None}},
                {'SurveyID': self.sid, 'Element': 'STAT', 'PrimaryAttribute': 'Survey Statistics',
                 'SecondaryAttribute': None, 'TertiaryAttribute': None,
                 'Payload': {'MobileCompatible': True, 'ID': 'Survey Statistics'}},
                {'SurveyID': self.sid, 'Element': 'QC', 'PrimaryAttribute': 'Survey Question Count',
                 'SecondaryAttribute': str(len(questions)), 'TertiaryAttribute': None, 'Payload': None},
                {'SurveyID': self.sid, 'Element': 'RS', 'PrimaryAttribute': rs,
                 'SecondaryAttribute': 'Default Response Set', 'TertiaryAttribute': None, 'Payload': None},
            ] + questions,
        }
        return survey


# =============================================================================
# 6. SURVEY TEXT (Markdown) AND CODEBOOK
# =============================================================================

def readable(s):
    s = re.sub(r'\{name:(\w+)\}', lambda m: '«initials of %s»' % m.group(1), s)
    s = s.replace('<div class="ios-figure"></div>', '\n\n  *[IOS picture: 7 pairs of circles, Self and Other, from separate to strongly overlapping]*')
    s = re.sub(r'<br\s*/?>', ' / ', s)
    s = re.sub(r'</?(b|strong)>', '**', s)
    s = re.sub(r'</?i>', '*', s)
    s = re.sub(r'<h3>(.*?)</h3>', r'**\1**\n\n', s)
    s = re.sub(r'</p>\s*<p>', '\n\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).strip()


def survey_markdown(wave):
    pages = build_pages(wave)
    lines = ['# Survey text: wave %d (T%d)' % (wave, wave), '',
             '*Generated by `build_qualtrics.py`; edit the texts there and rebuild. '
             'Every heading below is one page (one Qualtrics block).*', '']
    if wave == 1:
        lines += ['Random assignment (Qualtrics randomizer, evenly presented): `SOS_wording` = `sr` or `neutral`.', '']
    else:
        lines += ['`SOS_wording` is passed in the study URL, so each person gets the same wording as at T1.', '']
    for i, p in enumerate(pages, 1):
        lines += ['## %d. %s' % (i, p['name']), '']
        for q in p['questions']:
            cond = ''
            if q.get('show_if'):
                cond = ' *(shown only if `%s` = %d)*' % (q['show_if'][0], q['show_if'][1])
            if q['kind'] == 'DB':
                lines += [readable(q['text']), '']
            elif q['tag'] == 'sos_json':
                lines += ['**Self and Others Scale** (`sos_json`, plus embedded data `SOS_*`)', '',
                          readable(SOS_TEXT['intro']), '',
                          '- Instruction, condition **sr**: ' + SOS_TEXT['sr']['instruction'],
                          '- Instruction, condition **neutral**: ' + SOS_TEXT['neutral']['instruction'],
                          '- One step per person named (fixed order: partner/home, friend, family, work/other). '
                          'Prompt: "%s". The circle is labelled with the initials and the group.' % SOS_TEXT['prompt'],
                          '- Participants see only the square and circles; scores are 0 (corner) to 100 (fully on Self).', '']
            elif q['kind'] == 'MC':
                lines += ['**`%s`**%s: %s' % (q['tag'], cond, readable(q['text'])), '']
                lines += ['%s %s (%s)' % ('-', readable(lab), val) for lab, val in q['choices']]
                lines += ['']
            elif q['kind'] == 'TE':
                lines += ['**`%s`**%s: %s *[text box]*' % (q['tag'], cond, readable(q['text'])), '']
            elif q['kind'] == 'Matrix':
                lines += ['**`%s`**%s: %s' % (q['tag'], cond, readable(q['text'])), '',
                          'Response options: ' + ' | '.join('%s (%s)' % (readable(a), v) for a, v in q['answers']), '']
                tags = q['item_tags'] or ['%s_%d' % (q['tag'], j + 1) for j in range(len(q['items']))]
                lines += ['%d. `%s` %s' % (j + 1, t, readable(it)) for j, (t, it) in enumerate(zip(tags, q['items']))]
                lines += ['']
    lines += ['---', '', 'End of survey: redirect to Prolific (`%s`).' % PROLIFIC_REDIRECT]
    return '\n'.join(lines) + '\n'


def codebook_rows():
    rows = []
    for w in (1, 2):
        for p in build_pages(w):
            for q in p['questions']:
                waves = 'T1' if w == 1 else 'T2'
                if q['kind'] == 'DB':
                    continue
                base = dict(wave=waves, page=p['name'], label=q.get('label') or q['tag'])
                if q['kind'] == 'Matrix':
                    tags = q['item_tags'] or ['%s_%d' % (q['tag'], j + 1) for j in range(len(q['items']))]
                    vals = '; '.join('%s=%s' % (v, strip_html(a)) for a, v in q['answers'])
                    for j, (t, it) in enumerate(zip(tags, q['items'])):
                        note = ''
                        if q['attention'] and j == q['attention'][0]:
                            note = 'attention check: correct = %s' % q['attention'][1]
                        if t in q['reverse']:
                            note = 'reverse-scored'
                        rows.append(dict(base, variable=t, text=strip_html(it), values=vals, note=note))
                elif q['kind'] == 'MC':
                    vals = '; '.join('%s=%s' % (v, strip_html(a)) for a, v in q['choices'])
                    if q['multi']:
                        for j, (a, v) in enumerate(q['choices'], 1):
                            rows.append(dict(base, variable='%s_%d' % (q['tag'], j), text=strip_html(a),
                                             values='1=selected', note='multiple answer'))
                    else:
                        rows.append(dict(base, variable=q['tag'], text=strip_html(readable(q['text'])).replace('**', ''),
                                         values=vals, note='shown if %s=1' % q['show_if'][0] if q.get('show_if') else ''))
                    for j in sorted(q['text_entry']):
                        rows.append(dict(base, variable='%s_%d_TEXT' % (q['tag'], j), text='free text', values='',
                                         note=''))
                elif q['kind'] == 'TE':
                    note = 'JSON with all SOS data' if q['tag'] == 'sos_json' else ''
                    rows.append(dict(base, variable=q['tag'], text=strip_html(readable(q['text'])).replace('**', '')
                                     if q['tag'] != 'sos_json' else 'Self and Others Scale raw data',
                                     values='text', note=note))
    # Embedded data
    for f in ['PROLIFIC_PID', 'STUDY_ID', 'SESSION_ID', 'wave', 'SOS_wording'] + sos_fields():
        notes = {
            'SOS_wording': 'condition: sr = shared-reality instruction, neutral = "best pictures you and this person"',
            'SOS_status': 'complete / no_persons / error_no_mount',
            'SOS_n_persons': 'number of persons placed (categories with someone)',
        }
        m = re.match(r'SOS_(partner|friends|family|work)(_\w+)?$', f)
        if m and not m.group(2):
            notes[f] = 'SOS score 0–100 (0 = corner, 100 = fully on Self); empty if no person'
        rows.append(dict(wave='T1+T2', page='embedded data', variable=f, label='embedded data',
                         text='', values='', note=notes.get(f, 'see self-others-scale/README.md')))
    return rows


# =============================================================================
# 7. CLICK-THROUGH PREVIEW (a single HTML file, no Qualtrics needed)
# =============================================================================

def export_vars(pages):
    """Column names as Qualtrics exports them, in page order."""
    cols = []
    for p in pages:
        for q in p['questions']:
            if q['kind'] == 'DB':
                continue
            if q['kind'] == 'Matrix':
                cols += q['item_tags'] or ['%s_%d' % (q['tag'], i + 1) for i in range(len(q['items']))]
            elif q['kind'] == 'MC' and q['multi']:
                cols += ['%s_%d' % (q['tag'], i + 1) for i in range(len(q['choices']))]
            else:
                cols.append(q['tag'])
                cols += ['%s_%d_TEXT' % (q['tag'], j) for j in sorted(q.get('text_entry', ()))]
    return cols


def preview_pages(pages):
    out = []
    for p in pages:
        qs = []
        for q in p['questions']:
            d = {k: q.get(k) for k in ('kind', 'tag', 'text', 'horizontal', 'multi', 'force', 'js', 'multiline')}
            d['show_if'] = list(q['show_if']) if q.get('show_if') else None
            d['choices'] = [list(c) for c in q.get('choices', [])]
            d['text_entry'] = sorted(q.get('text_entry', ()))
            d['exclusive'] = sorted(q.get('exclusive', ()))
            if q['kind'] == 'Matrix':
                d['items'] = q['items']
                d['answers'] = [list(a) for a in q['answers']]
                d['item_tags'] = q['item_tags'] or ['%s_%d' % (q['tag'], i + 1) for i in range(len(q['items']))]
            qs.append(d)
        out.append({'name': p['name'], 'questions': qs})
    return out


def preview_html():
    template = open(os.path.join(HERE, 'preview_template.html'), encoding='utf-8').read()
    pages = {w: build_pages(w) for w in (1, 2)}
    sos = {k: SOS_TEXT[k] for k in ('intro', 'prompt', 'counter', 'start')}
    sos['sr'] = SOS_TEXT['sr']['instruction']
    sos['neutral'] = SOS_TEXT['neutral']['instruction']
    data = {
        'waves': {str(w): preview_pages(pages[w]) for w in (1, 2)},
        'vars': {str(w): export_vars(pages[w]) for w in (1, 2)},
        'sos': sos,
        'cats': [dict(id=c['id'], quadrant=c['quadrant'], short=c['short'], phrase=c['phrase']) for c in CATEGORIES],
        'iosDist': ios_distances(),
        'sosFields': sos_fields(),
    }
    js = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    lib = open(LIB, encoding='utf-8').read()
    return template.replace('%LIBRARY%', lib).replace('%DATA%', js)


# =============================================================================
# 8. MAIN
# =============================================================================

def main():
    os.makedirs(OUT, exist_ok=True)
    for w in (1, 2):
        survey = QSF(w).build()
        path = os.path.join(OUT, 'SOS_validation_T%d.qsf' % w)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(survey, f, ensure_ascii=False)
        nq = sum(1 for e in survey['SurveyElements'] if e['Element'] == 'SQ')
        print('wrote %s (%d questions, %.0f kB)' % (os.path.relpath(path, HERE), nq, os.path.getsize(path) / 1024))
    with open(os.path.join(OUT, 'sos_question.js'), 'w', encoding='utf-8') as f:
        f.write(sos_question_js())
    with open(os.path.join(OUT, 'ios_question.js'), 'w', encoding='utf-8') as f:
        f.write(ios_question_js())
    with open(os.path.join(HERE, 'SURVEY_TEXT.md'), 'w', encoding='utf-8') as f:
        f.write(survey_markdown(1) + '\n\n' + survey_markdown(2))
    os.makedirs(os.path.join(HERE, 'preview'), exist_ok=True)
    with open(os.path.join(HERE, 'preview', 'SOS_study_preview.html'), 'w', encoding='utf-8') as f:
        f.write(preview_html())
    print('wrote preview/SOS_study_preview.html (open in any browser to click through the study)')
    rows = codebook_rows()
    with open(os.path.join(HERE, 'codebook.csv'), 'w', encoding='utf-8', newline='') as f:
        wtr = csv.DictWriter(f, fieldnames=['wave', 'page', 'variable', 'label', 'text', 'values', 'note'])
        wtr.writeheader()
        wtr.writerows(rows)
    print('wrote qualtrics/sos_question.js, qualtrics/ios_question.js, SURVEY_TEXT.md, codebook.csv (%d rows)' % len(rows))
    if any('[SR-G item' in i for i in SRG_ITEMS):
        print('\nWARNING: the SR-G items are still placeholders. Paste the exact items into SRG_ITEMS '
              '(build_qualtrics.py) and rebuild before running the study.', file=sys.stderr)


if __name__ == '__main__':
    main()
