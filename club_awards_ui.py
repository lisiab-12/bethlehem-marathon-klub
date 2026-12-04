"""Simplified committee award preview for Skillie V3.2.

No second verification queue, no member IDs, no manual event designation.
The 2026 Excel data remains provisional; no official winner is declared here.
"""
from collections import defaultdict
import pandas as pd
import streamlit as st
from club_rules_engine import (km_rankings, known_half_marathon_rankings,
                               comrades_results, comrades_first_by_group, fmt_time)
from skillie_logic import club_champs_event, derive_category


def _t(lang,en,af):
    return af if lang=='AFR' else en


def _safe_csv(df):
    safe=df.copy()
    for col in safe.select_dtypes(include='object').columns:
        safe[col]=safe[col].map(lambda v:"'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v)
    return safe.to_csv(index=False).encode('utf-8-sig')


def _table(title,rows,lang,filename):
    t=lambda en,af:_t(lang,en,af)
    st.markdown('#### '+title)
    if not rows:
        st.info(t('No matching results recorded yet.','Nog geen ooreenstemmende uitslae nie.'))
        return
    df=pd.DataFrame(rows)
    st.dataframe(df,hide_index=True,use_container_width=True)
    st.download_button(t('Download table (CSV)','Laai tabel af (CSV)'),
                       _safe_csv(df),file_name=filename,mime='text/csv')


def render_club_awards(sb,df,profiles,user_id,lang,season_default):
    t=lambda en,af:_t(lang,en,af)
    st.markdown('### '+t('Awards made simple','Pryse eenvoudig gemaak'))
    st.caption(t('These are provisional calculations. The club confirms official winners. Missing or duplicate imported results can affect rankings.',
                 'Hierdie is voorlopige berekeninge. Die klub bevestig amptelike wenners. Ontbrekende of dubbele invoere kan ranglyste beïnvloed.'))
    years=sorted({int(season_default)}|{int(x) for x in df.get('season_year',pd.Series(dtype=int)).dropna()},reverse=True)
    year=st.selectbox(t('Season','Seisoen'),years,key='v32_club_award_year')
    records=[r for r in df.to_dict('records') if int(r.get('season_year') or 0)==year]
    menu=['Sportsman & Sportswoman','Most half marathons','Comrades','Club Champs','Comrades milestones']
    choice=st.selectbox(t('Choose an award','Kies ’n prys'),menu,
                        format_func=lambda item:{
                        'Sportsman & Sportswoman':t('Sportsman & Sportswoman','Sportman en Sportvrou'),
                        'Most half marathons':t('Most half marathons','Meeste halfmarathons'),
                        'Comrades':'Comrades','Club Champs':t('Club Champs races','Klubkampioenskap-wedlope'),
                        'Comrades milestones':t('Comrades milestones','Comrades-mylpale')}[item],
                        key='v32_awards_kind')
    if choice=='Sportsman & Sportswoman':
        st.caption(t('Based on qualifying race kilometres, not finishing time. Results with missing distances produce incomplete totals.',
                     'Gebaseer op kwalifiserende wedloopkilometers, nie eindtyd nie. Ontbrekende afstande gee onvolledige totale.'))
        a,b=st.columns(2)
        for col,group,title,filename in [(a,'MANS',t('Sportsman','Sportman'),'sportsman'),
                                         (b,'VROUE',t('Sportswoman','Sportvrou'),'sportswoman')]:
            ranking=km_rankings(records,year,group)
            display=[{'Rank / Plek':r['rank'],'Athlete / Atleet':r['athlete'],
                      'Race entries / Wedlope':r['eligible_races'],'Km':r['kilometres'],
                      'Missing distances / Afstande ontbreek':r['missing_distances']} for r in ranking]
            with col:_table(title,display,lang,f'skillie_{filename}_{year}.csv')
    elif choice=='Most half marathons':
        ranking=known_half_marathon_rankings(records,year)
        display=[{'Rank / Plek':r['rank'],'Athlete / Atleet':r['athlete'],
                  'Group / Groep':r['group'],'21.1 km races / Wedlope':r['count']} for r in ranking]
        _table(t('Most 21.1 km races','Meeste 21,1 km-wedlope'),display,lang,f'skillie_21s_{year}.csv')
    elif choice=='Comrades':
        st.caption(t('Fastest times and club time-band points. Existing official Gold records are respected, but no separate Gold verification step is required here.',
                     'Vinnigste tye en klubskaalpunte. Bestaande amptelike Goud-rekords bly geldig, sonder ’n ekstra Goud-bevestigingsstap hier.'))
        try:
            saved_gold=sb.table('bmk_comrades_gold_verifications').select('result_id').execute().data or []
            gold_ids={str(g['result_id']) for g in saved_gold}
        except Exception:
            gold_ids=set()
        results=comrades_results(records,year,gold_ids)

        best_m=comrades_first_by_group(results,'MANS')
        best_w=comrades_first_by_group(results,'VROUE')
        c1,c2=st.columns(2)
        c1.metric(t('First man','Eerste man'),best_m['athlete'] if best_m else '—',
                  fmt_time(best_m['finish_seconds']) if best_m else None)
        c2.metric(t('First woman','Eerste vrou'),best_w['athlete'] if best_w else '—',
                  fmt_time(best_w['finish_seconds']) if best_w else None)
        display=[{'Athlete / Atleet':r['athlete'],'Group / Groep':r['group'],
                  'Race / Wedloop':r['race_name'],'Km':r['distance_km'],
                  'Finish time / Eindtyd':fmt_time(r['finish_seconds']),
                  'Time band / Tydgroep':r['medal'],'Club points / Punte':r['points']}
                 for r in results]
        _table('Comrades',display,lang,f'skillie_comrades_{year}.csv')
    elif choice=='Club Champs':
        st.caption(t('Automatically recognises Surrender Hill, MadMac, Mielie Maraton – Welkom and Ke Moja. This shows participation and recorded times, NOT official winner points until the club confirms the calculation.',
                     'Herken Surrender Hill, MadMac, Mielie Maraton – Welkom en Ke Moja outomaties. Dit wys deelname en eindtye, NIE amptelike wennerpunte voordat die klub die berekening bevestig nie.'))
        matched=[]
        athletes=defaultdict(set)
        for r in records:
            if r.get('status')!='Approved':continue
            event=club_champs_event(r.get('race_name'))
            if event:
                athletes[str(r.get('member_id'))].add(event)
                matched.append({'Athlete / Atleet':r.get('athlete','—'),
                    'Event / Wedloop':event,'Distance / Afstand':r.get('distance_km'),
                    'Finish time / Eindtyd':fmt_time(r.get('finish_seconds')),
                    'Date / Datum':r.get('race_date') or 'Not recorded'})
        _table(t('Club Champs race results','Klubkampioenskap-uitslae'),matched,lang,f'skillie_club_champs_{year}.csv')
    else:
        st.caption(t('Milestone numbers are reported when runners record Comrades. Old verified milestones are also shown where available. A single 2026 Excel sheet cannot establish lifetime completion counts.',
                     'Mylpaalnommers word ingevoer wanneer Comrades aangeteken word. Vorige bevestigde mylpale verskyn waar beskikbaar. Een Excel-jaar bewys nie lewenslange Comrades-voltooiings nie.'))
        observed={}
        for r in records:
            try: num=int(r.get('comrades_finish_number') or 0)
            except (TypeError,ValueError):num=0
            if derive_category(r)=='Comrades' and num in (10,20,30) and r.get('status')=='Approved':
                observed[(r.get('athlete'),num)]={'Athlete / Atleet':r.get('athlete'),
                   'Comrades milestone / Mylpaal':num,'Source / Bron':t('Athlete reported','Atleet aangemeld')}
        try:
            m=sb.table('bmk_comrades_milestones').select('member_id,milestone_number,milestone_year').eq('milestone_year',year).execute().data or []
            names={str(p['id']):p['display_name'] for p in profiles}
            for item in m:
                name=names.get(str(item['member_id']))
                if name:
                    num=int(item['milestone_number'])
                    observed[(name,num)]={'Athlete / Atleet':name,'Comrades milestone / Mylpaal':num,
                         'Source / Bron':t('Club record','Klubrekord')}
        except Exception:
            pass
        for target in [10,20,30]:
            rows=[x for x in observed.values() if x['Comrades milestone / Mylpaal']==target]
            _table(f'Comrades {target}',rows,lang,f'skillie_comrades_{target}_{year}.csv')
