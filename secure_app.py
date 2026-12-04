"""Skillie member-first Streamlit UI — role-limited Supabase client, no service key."""
from datetime import date
from html import escape
from pathlib import Path
from io import BytesIO
import base64
import csv
import zipfile

import pandas as pd
import streamlit as st
from supabase import create_client

from skillie_logic import CATEGORIES, FIXED_KM, season_year, season_label, display_time, derive_category, metrics
from club_awards_ui import render_club_awards
from season_manager_ui import render_season_manager

ROLE_LABELS = {'member':'Member', 'committee':'Committee', 'awards_admin':'Awards admin', 'super_admin':'Super admin'}


def _t(lang,en,af):
    return af if lang=='AFR' else en


def _client():
    if 'bmk_db_client' not in st.session_state:
        st.session_state.bmk_db_client=create_client(st.secrets['BMK_SUPABASE_URL'],st.secrets['BMK_SUPABASE_KEY'])
    return st.session_state.bmk_db_client


def _user(sb):
    try:
        sess=sb.auth.get_session()
        return sb.auth.get_user(sess.access_token).user if sess and sess.access_token else None
    except Exception:
        return None


def _all(make_query):
    result=[]
    for start in range(0, 50000, 1000):
        batch=make_query().range(start,start+999).execute().data or []
        result.extend(batch)
        if len(batch)<1000:
            return result
    raise ValueError('Too many rows to display; please contact admin')


def _css():
    st.markdown('''<style>
    :root {color-scheme:light!important}
    .stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#F6F0E7!important;color:#25201B!important}
    [data-testid="stSidebar"],[data-testid="stSidebarContent"]{background:#FFFCF7!important;color:#25201B!important}
    .stApp :is(h1,h2,h3,h4,h5,h6){color:#25201B!important}
    .stApp [data-testid="stMarkdownContainer"] :is(p,li,strong), .stApp [data-testid="stWidgetLabel"] *, .stApp label * {color:#29231F!important;opacity:1!important;-webkit-text-fill-color:#29231F!important}
    .stApp [data-testid="stCaptionContainer"] *{color:#574B41!important}
    .stApp input,.stApp textarea,.stApp [data-baseweb="select"]>div,.stApp [data-baseweb="input"]{background:white!important;color:#29231F!important;-webkit-text-fill-color:#29231F!important}
    .stApp [data-baseweb="select"] span{color:#29231F!important}
    .stApp [data-testid="stForm"]{background:#FFFCF7!important;border:1px solid #DFCFBF!important;border-radius:16px;padding:18px}
    .stApp [data-testid="stMetric"]{background:white!important;border:1px solid #E2D6C9;border-radius:15px;padding:15px}
    .stApp [data-testid="stMetricLabel"] *,.stApp [data-testid="stMetricValue"] *{color:#25201B!important}
    .stApp [data-testid="stMetricValue"]{color:#25201B!important}
    .stApp .stButton button[kind="primary"],.stApp [data-testid="stFormSubmitButton"] button{background:#B74715!important;color:white!important;border:0!important;font-weight:750!important}
    .stApp .stButton button[kind="primary"] *, .stApp [data-testid="stFormSubmitButton"] button *{color:white!important;-webkit-text-fill-color:white!important}
    .stApp [data-testid="stAlert"] *{color:#29231F!important;-webkit-text-fill-color:#29231F!important}
    .stApp [data-testid="stDataFrame"]{background:#fff!important;border-radius:12px;overflow:hidden}
    .skillie-hero{background:linear-gradient(120deg,#A63C18,#D95116,#F29A47);padding:22px 26px;border-radius:18px;margin:8px 0 20px;color:#FFF!important}
    .skillie-hero *{color:#FFF!important;-webkit-text-fill-color:#FFF!important}
    .skillie-hero h2{margin:0;font-size:25px}.skillie-hero p{margin:5px 0 0;font-size:14px}
    .skillie-bingo{padding:13px;background:#FFFFFF;border:1px solid #DECDB9;border-radius:12px;text-align:center;margin:4px}
    .skillie-bingo b{font-size:15px;color:#2A241E}.skillie-bingo span{font-size:13px;color:#5E4C40}
    [data-testid="stSidebar"] [role="radiogroup"] label{background:#FFF!important;border:1px solid #D8C9B7;border-radius:11px;padding:9px!important}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#FFEADB!important;border-color:#C6511B!important}
    .stApp [data-testid="stTabs"] [role="tab"]{color:#29231F!important;background:white!important;border-radius:8px;padding:10px!important}
    .stApp [data-testid="stTabs"] [role="tab"][aria-selected="true"]{background:#F9E2D1!important;border-bottom:3px solid #B74715!important}
    </style>''',unsafe_allow_html=True)


def _logo():
    p=Path(__file__).resolve().parent/'logo.png'
    if p.exists():
        encoded=base64.b64encode(p.read_bytes()).decode('ascii')
        st.sidebar.markdown(f'<img src="data:image/png;base64,{encoded}" alt="Skillie" style="width:100%;max-width:210px;height:auto;margin:0 auto 12px;display:block"/>',unsafe_allow_html=True)
    else:
        st.sidebar.title('🐢 Skillie')


def _df(rows):
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def _results_table(rows,lang,show_name=False):
    t=lambda en,af:_t(lang,en,af)
    out=[]
    for r in rows:
        item={}
        if show_name:
            item[t('Athlete','Atleet')]=r.get('athlete') or '—'
        item[t('Race','Wedloop')]=r.get('race_name') or '—'
        item[t('Race date','Wedloopdatum')]=str(r.get('race_date') or '—')[:10]
        item[t('Category','Kategorie')]=derive_category(r)
        item[t('Distance (km)','Afstand (km)')]=r.get('distance_km')
        item[t('Finish time','Eindtyd')]=display_time(r.get('finish_seconds'))
        item[t('Season','Seisoen')]=r.get('season_year')
        raw_status=r.get('status','—')
        item[t('Status','Status')]=t('Recorded','Aangeteken') if raw_status=='Approved' else (t('Imported','Ingevoer') if raw_status=='Imported' else raw_status)
        out.append(item)
    df=_df(out)
    if df.empty:
        st.info(t('No results found.','Geen uitslae gevind nie.'))
    else:
        st.dataframe(df,hide_index=True,use_container_width=True)
    return df


def _csv_bytes(df):
    safe=df.copy()
    for col in safe.select_dtypes(include='object').columns:
        safe[col]=safe[col].map(lambda v: ("'"+v) if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v)
    return safe.to_csv(index=False).encode('utf-8-sig')


def _member_results(sb,user_id):
    online=_all(lambda:sb.table('race_results').select('id,member_id,race_name,race_date,season_year,race_category,discipline,distance_km,finish_seconds,status,created_at,import_source_ref').eq('member_id',user_id))
    historic=[]
    athletes=sb.table('bmk_athletes').select('id').eq('auth_user_id',user_id).execute().data or []
    if athletes:
        historic=_all(lambda:sb.table('bmk_historical_results').select('id,source_ref,race_name,race_date,season_year,race_category,distance_km,finish_seconds,status').eq('athlete_id',athletes[0]['id']))
    promoted={str(r['import_source_ref']) for r in online if r.get('import_source_ref')}
    history=[dict(r,discipline='Trail' if r.get('race_category')=='Buite Sport' else 'Road') for r in historic if r['source_ref'] not in promoted]
    return online+history


def _member_page(sb,profile,user,lang,page):
    t=lambda en,af:_t(lang,en,af)
    if page== 'Add a race':
        st.subheader(t('Add a race','Voeg ’n wedloop by'))
        st.caption(t('Your result will be saved immediately. No committee approval needed.',
                     'Jou uitslag word onmiddellik gestoor. Geen komiteegoedkeuring is nodig nie.'))
        # Outside st.form: changing the category immediately reveals its correct
        # distance field. Streamlit form controls alone do not trigger reruns.
        category=st.selectbox(t('Race distance / category','Wedloopafstand / kategorie'),CATEGORIES,key='new_race_cat')
        if category in FIXED_KM:
            distance=float(FIXED_KM[category])
            st.caption(f'{t("Distance","Afstand")}: {distance:g} km')
        else:
            distance=st.number_input(t('Actual distance (km)','Werklike afstand (km)'),
                                     min_value=0.1,max_value=1000.0,
                                     value=86.0 if category=='Comrades' else 21.1,
                                     step=0.1,key='new_race_km')
        when=st.date_input(t('Race date','Wedloopdatum'),value=date.today(),max_value=date.today(),key='new_race_day')
        st.caption(t(f'This race belongs to the {season_year(when)} season ({season_label(season_year(when))}).',
                     f'Hierdie wedloop val in die {season_year(when)}-seisoen ({season_label(season_year(when))}).'))
        with st.form('new_race',clear_on_submit=True):
            name=st.text_input(t('Race name','Wedloopnaam'),placeholder=t('e.g. Surrender Hill','bv. Surrender Hill'))
            discipline=st.selectbox(t('Race type','Wedlooptipe'),['Road','Trail','Cross-country','Track','Other'],index=1 if category=='Buite Sport' else 0)
            st.markdown('**'+t('Finish time','Eindtyd')+'**')
            a,b,c=st.columns(3)
            h=a.number_input(t('Hours','Ure'),0,240,value=0,step=1)
            m=b.number_input(t('Minutes','Minute'),0,59,value=0,step=1)
            s=c.number_input(t('Seconds','Sekondes'),0,59,value=0,step=1)
            saved=st.form_submit_button(t('Save race result','Stoor wedloopuitslag'),type='primary',use_container_width=True)
        if saved:
            seconds=int(h)*3600+int(m)*60+int(s)
            if not name.strip() or seconds<=0:
                st.error(t('Enter a race name and finishing time greater than zero.', 'Vul ’n wedloopnaam en ’n eindtyd groter as nul in.'))
            elif len(name.strip())>200:
                st.error(t('Race name is too long.','Wedloopnaam is te lank.'))
            else:
                try:
                    sb.table('race_results').insert({'member_id':str(user.id),'race_name':name.strip(),
                        'race_date':when.isoformat(),'season_year':season_year(when),
                        'race_category':category,'discipline':discipline,
                        'distance_km':float(distance),'finish_seconds':seconds,'status':'Approved'}).execute()
                    st.success(t('Saved! Your race is on your dashboard.', 'Gestoor! Jou wedloop is op jou oorsig.'))
                    st.balloons()
                except Exception:
                    st.error(t('Could not save. Ask the administrator to run the Skillie V3 database update first.',
                               'Kon nie stoor nie. Vra die administrateur om eers die Skillie V3-databasisopdatering uit te voer.'))
        return
    if page=='Search athletes':
        st.subheader(t('Find athletes','Soek atlete'))
        st.caption(t('Search club members by name. Individual race results remain visible only to the athlete and committee.',
                     'Soek klublede op naam. Individuele wedloopuitslae bly net vir die atleet en komitee sigbaar.'))
        try:
            names=sb.rpc('bmk_member_names').execute().data or []
        except Exception:
            st.error(t('Athlete search is unavailable until the database update is installed.',
                       'Atleetsoektog is nie beskikbaar voordat die databasisopdatering geïnstalleer is nie.'))
            return
        search=st.text_input(t('Search by name','Soek op naam'),key='member_name_search')
        rows=[{'Athlete / Atleet':v['display_name']} for v in names if search.casefold() in v['display_name'].casefold()]
        if rows:
            st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
        else:
            st.info(t('No matching athletes.','Geen ooreenstemmende atlete nie.'))
        return
    if page=='Leaderboards':
        _leaderboards(sb,lang)
        return
    try:
        rows=_member_results(sb,str(user.id))
    except Exception:
        st.error(t('Could not load race history. Please contact the administrator.',
                   'Kon nie wedloopgeskiedenis laai nie. Kontak asseblief die administrateur.'))
        return
    years=sorted(set([season_year(date.today())]+[int(r['season_year']) for r in rows if r.get('season_year')]),reverse=True)
    year=st.selectbox(t('My season','My seisoen'),years,format_func=lambda y:f'{y} · {season_label(y)}',key='member_season')
    relevant=[r for r in rows if int(r.get('season_year') or 0)==year]
    summary=metrics(relevant,year)
    a,b,c=st.columns(3)
    a.metric(t('Races completed','Wedlope voltooi'),summary['races'])
    b.metric(t('Total race distance','Totale wedloopafstand'),f'{summary["km"]:,.1f} km')
    c.metric(t('Total race time','Totale wedlooptyd'),display_time(summary['seconds']))
    if summary['timed_races']!=summary['races']:
        st.caption(t(f'Total time includes {summary["timed_races"]} races with recorded finishing times.',
                     f'Totale tyd sluit {summary["timed_races"]} wedlope met aangetekende eindtye in.'))
    st.subheader(t('Your race bingo card','Jou wedloop-bingokaart'))
    cols=st.columns(3)
    for i,cat in enumerate(CATEGORIES[:6]):
        item=summary['categories'].get(cat,{'count':0})
        n=item['count']
        mark='✓' if n else '○'
        elapsed=display_time(item.get('seconds')) if item.get('timed_count') else '—'
        with cols[i%3]:
            st.markdown(f'<div class="skillie-bingo"><b>{mark} {escape(cat)}</b><br><span>{n} {t("race(s)","wedloop(e)")} · {elapsed}</span></div>',unsafe_allow_html=True)
    st.caption(t('Ticked categories represent at least one recorded race this season.',
                 'Afgemerkte kategorieë beteken ten minste een aangetekende wedloop hierdie seisoen.'))
    if st.button(t('➕ Add another race','➕ Voeg nog ’n wedloop by'),type='primary'):
        st.session_state['skillie_nav_override']='Add a race'
        st.rerun()
    st.subheader(t('My race results','My wedloopuitslae'))
    search=st.text_input(t('Search my races','Soek my wedlope'),key='my_race_search')
    filtered=[r for r in relevant if search.casefold() in str(r.get('race_name') or '').casefold()]
    _results_table(filtered,lang)
    if filtered:
        st.download_button(t('Download my results (CSV)','Laai my uitslae af (CSV)'),
                           _csv_bytes(_results_table_as_df(filtered,lang)),f'my_races_{year}.csv','text/csv')
    st.caption(t('Historical imports with incomplete information may still appear as Imported. New submissions save immediately.',
                 'Onvolledige historiese invoere kan nog as Ingevoer verskyn. Nuwe inskrywings word onmiddellik gestoor.'))


def _results_table_as_df(rows,lang,show_name=False):
    t=lambda en,af:_t(lang,en,af)
    out=[]
    for r in rows:
        item={}
        if show_name: item[t('Athlete','Atleet')]=r.get('athlete','—')
        item[t('Race','Wedloop')]=r.get('race_name')
        item[t('Date','Datum')]=r.get('race_date') or ''
        item[t('Race category','Wedloopkategorie')]=derive_category(r)
        item[t('Distance (km)','Afstand (km)')]=r.get('distance_km')
        item[t('Finish time','Eindtyd')]=display_time(r.get('finish_seconds'))
        item[t('Season','Seisoen')]=r.get('season_year')
        raw_status=r.get('status')
        item[t('Status','Status')]=t('Recorded','Aangeteken') if raw_status=='Approved' else (t('Imported','Ingevoer') if raw_status=='Imported' else raw_status)
        out.append(item)
    return _df(out)


def _leaderboards(sb,lang):
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('Club leaderboards','Klubranglyste'))
    st.caption(t('Names and placings only. Your private race history is not displayed here.',
                 'Slegs name en plekke. Jou private wedloopgeskiedenis word nie hier gewys nie.'))
    try:
        season_rows=sb.table('bmk_seasons').select('season_year').execute().data or []
        choices=sorted({season_year(date.today())}|{int(r['season_year']) for r in season_rows},reverse=True)
    except Exception:
        choices=[season_year(date.today()),season_year(date.today())-1]
    year=st.selectbox(t('Running season','Hardloopseisoen'),choices,
                      format_func=lambda y:f'{y} · {season_label(y)}',key='leader_year')
    try:
        rows=sb.rpc('bmk_member_leaderboard',{'target_season':int(year)}).execute().data or []
    except Exception:
        st.error(t('Leaderboard not ready. Install the V3 Supabase update first.',
                   'Ranglys nie gereed nie. Installeer eers die V3 Supabase-opdatering.'))
        return
    labels={'sportsman':t('Sportsman of the Year','Sportman van die Jaar'),
            'sportswoman':t('Sportswoman of the Year','Sportvrou van die Jaar'),
            'half_marathons':t('Most half marathons','Meeste halfmarathons'),
            'comrades_men':t('Comrades — Men','Comrades — Mans'),
            'comrades_women':t('Comrades — Women','Comrades — Vroue'),
            'milestones':t('Comrades 10th / 20th / 30th','Comrades 10de / 20ste / 30ste')}
    category=st.selectbox(t('Award','Prys'),list(labels),format_func=lambda v:labels[v],key='lb_category')
    search=st.text_input(t('Search athlete name','Soek atleet se naam'),key='lb_search')
    if category=='milestones':
        try:
            milestone_rows=sb.rpc('bmk_member_milestones',{'target_season':int(year)}).execute().data or []
        except Exception:
            milestone_rows=[]
        table=[{t('Milestone','Mylpaal'):f"{r['milestone_number']} Comrades",
                t('Athlete','Atleet'):r['display_name']}
               for r in milestone_rows if search.casefold() in r['display_name'].casefold()]
    else:
        matching=[r for r in rows if r['award_key']==category and search.casefold() in r['display_name'].casefold()]
        table=[{t('Position','Plek'):r['rank_no'],t('Athlete','Atleet'):r['display_name'],
                **({t('Finish time','Eindtyd'):r['finish_time']} if category.startswith('comrades') else {})}
               for r in matching]
    if table:st.dataframe(pd.DataFrame(table),hide_index=True,use_container_width=True)
    else:st.info(t('No rankings available yet for this award.',
                   'Nog geen ranglys vir hierdie prys beskikbaar nie.'))
    st.caption(t('Provisional standings. The committee must verify official year-end awards.',
                 'Voorlopige stand. Die komitee moet amptelike jaareindpryse bevestig.'))


def _committee_rows(sb):
    profiles=_all(lambda:sb.table('profiles').select('id,display_name,member_group,age_category,role,active'))
    athlete_dir=_all(lambda:sb.table('bmk_athletes').select('id,display_name,auth_user_id,identity_status'))
    memberships=_all(lambda:sb.table('bmk_season_memberships').select('athlete_id,season_year,member_group,membership_status'))
    online=_all(lambda:sb.table('race_results').select('id,member_id,race_name,race_date,season_year,race_category,discipline,distance_km,finish_seconds,status,created_at,import_source_ref'))
    history=_all(lambda:sb.table('bmk_historical_results').select('id,athlete_id,source_ref,race_name,race_date,season_year,race_category,distance_km,finish_seconds,status,created_at'))
    profile_map={str(p['id']):p for p in profiles}
    athlete_map={str(a['id']):a for a in athlete_dir}
    athlete_by_login={str(a['auth_user_id']):a for a in athlete_dir if a.get('auth_user_id')}
    membership_map={(str(m['athlete_id']),int(m['season_year'])):m for m in memberships}
    result=[]
    promoted={str(r['import_source_ref']) for r in online if r.get('import_source_ref')}
    for r in online:
        p=profile_map.get(str(r['member_id']),{})
        a=athlete_by_login.get(str(r['member_id']),{})
        group=membership_map.get((str(a.get('id')),int(r['season_year'])),{}).get('member_group') or p.get('member_group','ANDER')
        result.append(dict(r,athlete=p.get('display_name','Unknown'),group=group,source_kind='Online'))
    for r in history:
        if str(r.get('source_ref')) in promoted:continue
        a=athlete_map.get(str(r['athlete_id']),{})
        group=membership_map.get((str(r['athlete_id']),int(r['season_year'])),{}).get('member_group','ANDER')
        link=str(a.get('auth_user_id') or 'historical:'+str(r['athlete_id']))
        result.append(dict(r,member_id=link,athlete=a.get('display_name','Unknown'),group=group,
                           source_kind='Historical',discipline='Trail' if r.get('race_category')=='Buite Sport' else 'Road',
                           id='historical:'+str(r['id'])))
    return result, profiles, athlete_dir, memberships, history, online


def _zip_exports(tables):
    output=BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for title,rows in tables.items():
            df=pd.DataFrame(rows)
            # Excel-safe CSV: prevent formula injection from member-provided race names.
            for col in df.select_dtypes(include='object').columns:
                df[col]=df[col].map(lambda v: ("'"+v) if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v)
            z.writestr(f'{title}.csv',df.to_csv(index=False).encode('utf-8-sig'))
    return output.getvalue()


def _committee(sb,lang,profile,user_id):
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('Committee dashboard','Komitee-oorsig'))
    try:
        rows,profiles,athletes,memberships,history,online=_committee_rows(sb)
    except Exception:
        st.error(t('Could not load committee results.','Kon nie komitee-uitslae laai nie.'))
        return
    st.caption(t('Search, filter and export results. New races no longer need approval.',
                 'Soek, filter en voer uitslae uit. Nuwe wedlope benodig nie meer goedkeuring nie.'))
    a,b,c=st.columns(3)
    a.metric(t('Recorded races','Aangetekende wedlope'),len(rows))
    b.metric(t('Known race times','Bekende wedlooptye'),sum(r.get('finish_seconds') is not None for r in rows))
    c.metric(t('Athletes in directory','Atlete in register'),len(athletes))
    tab_results,tab_awards,tab_admin=st.tabs([t('Search & results','Soek en uitslae'),
                        t('Awards','Pryse'), t('Manage club','Bestuur klub')])
    with tab_results:
        years=sorted({season_year(date.today())}|{int(r['season_year']) for r in rows if r.get('season_year')},reverse=True)
        a,b,c=st.columns(3)
        yr=a.selectbox(t('Season','Seisoen'),years,format_func=lambda y:f'{y} · {season_label(y)}',key='cm_year')
        group=b.selectbox(t('Group','Groep'),['All','MANS','VROUE','ANDER'],key='cm_group')
        category=c.selectbox(t('Distance / category','Afstand / kategorie'),['All']+list(CATEGORIES),key='cm_cat')
        search=st.text_input(t('Search athlete name or race name','Soek atleetnaam of wedloopnaam'),key='cm_name_search')
        matches=[r for r in rows if int(r.get('season_year') or 0)==yr
                 and (group=='All' or r.get('group')==group)
                 and (category=='All' or derive_category(r)==category)
                 and (search.casefold() in str(r.get('athlete') or '').casefold()
                      or search.casefold() in str(r.get('race_name') or '').casefold())]
        event=st.selectbox(t('Specific race','Spesifieke wedloop'),['All']+sorted({r.get('race_name') for r in matches if r.get('race_name')}),key='cm_race')
        if event!='All':matches=[r for r in matches if r.get('race_name')==event]
        ordering=st.selectbox(t('Sort results by','Rangskik uitslae volgens'),
             ['Latest date','Fastest time','Athlete name','Longest distance'],key='cm_sort',
             format_func=lambda v:{'Latest date':t('Latest date','Nuutste datum'),
                                   'Fastest time':t('Fastest time','Vinnigste tyd'),
                                   'Athlete name':t('Athlete name','Atleetnaam'),
                                   'Longest distance':t('Longest distance','Langste afstand')}[v])
        if ordering=='Fastest time':
            matches.sort(key=lambda r:(r.get('finish_seconds') is None,int(r.get('finish_seconds') or 999999999)))
            if category=='All':
                st.caption(t('For fair fastest-time comparisons, select a single distance first.',
                             'Vir billike tydvergelykings, kies eers een afstand.'))
        elif ordering=='Latest date':
            matches.sort(key=lambda r:str(r.get('race_date') or ''),reverse=True)
        elif ordering=='Athlete name':
            matches.sort(key=lambda r:str(r.get('athlete') or '').casefold())
        elif ordering=='Longest distance':
            matches.sort(key=lambda r:float(r.get('distance_km') or 0),reverse=True)
        _results_table(matches,lang,True)
        st.download_button(t('Export filtered results (CSV)','Voer gefiltreerde uitslae uit (CSV)'),
                          _csv_bytes(_results_table_as_df(matches,lang,True)),f'skillie_filtered_{yr}.csv','text/csv')
        st.markdown('#### '+t('Export all committee tables','Voer alle komiteetabelle uit'))
        st.caption(t('Private export for authorised committee use. Contains member names and detailed race results.',
                     'Privaat uitvoer vir gemagtigde komiteelede. Bevat lede se name en volledige wedloopuitslae.'))
        tables={'All_results':_results_table_as_df(rows,lang,True).to_dict('records'),
                'Member_profiles':profiles,'Athlete_directory':athletes,
                'Season_memberships':memberships,
                'Historical_results':history,'Online_results':online}
        try:
            tables['Seasons']=_all(lambda:sb.table('bmk_seasons').select('season_year,title,state'))
        except Exception:
            pass
        for tbl in ['bmk_club_champ_events','bmk_comrades_milestones','bmk_comrades_gold_verifications']:
            try:
                tables[tbl]=_all(lambda tbl=tbl:sb.table(tbl).select('*'))
            except Exception:
                pass
        st.download_button(t('Download all tables (ZIP of CSV files)','Laai alle tabelle af (ZIP met CSV-lêers)'),
                           _zip_exports(tables),'skillie_committee_export.zip','application/zip',type='primary')
    with tab_awards:
        if profile['role'] not in ('awards_admin','super_admin'):
            st.info(t('Full award management is available to an Awards Admin or Super Admin. All committee users can export results.',
                      'Volledige prysbestuur is beskikbaar vir Prysadministrateurs of Superadministrateurs. Alle komiteelede kan uitslae uitvoer.'))
        else:
            df=_df(rows)
            render_club_awards(sb,df,profiles,user_id,lang,season_year(date.today()))
    with tab_admin:
        if profile['role'] in ('committee','super_admin'):
            with st.expander(t('Athlete directory and seasons','Atleetregister en seisoene')):
                render_season_manager(sb,lang,profile['role'],user_id)
        if profile['role']=='super_admin':
            st.markdown('#### '+t('Manage access rights','Bestuur toegangsregte'))
            st.caption(t('Assign roles to existing invited users. Passwords are never shown.',
                         'Ken rolle aan bestaande genooide gebruikers toe. Wagwoorde word nooit vertoon nie.'))
            choices={str(p['id']):p for p in profiles if str(p['id'])!=user_id}
            if choices:
                target=st.selectbox(t('Member','Lid'),list(choices),
                                    format_func=lambda v:f"{choices[v]['display_name']} ({ROLE_LABELS.get(choices[v]['role'],choices[v]['role'])})",
                                    key='cm_role_target')
                wanted=st.selectbox(t('New access level','Nuwe toegangsvlak'),list(ROLE_LABELS),
                                    format_func=lambda r:ROLE_LABELS[r],key='cm_role_new')
                confirm=st.checkbox(t('I confirm this person needs the selected access level.',
                                      'Ek bevestig hierdie persoon benodig die gekose toegangsvlak.'),key='cm_role_confirm')
                if st.button(t('Save access rights','Stoor toegangsregte'),type='primary',disabled=not confirm):
                    try:
                        sb.rpc('bmk_set_user_role',{'target_user':target,'new_role':wanted}).execute()
                        st.success(t('Access level updated.','Toegangsvlak opgedateer.'))
                        st.rerun()
                    except Exception:
                        st.error(t('Could not change role. Confirm the database migration was run.',
                                   'Kon nie die rol verander nie. Bevestig die databasisopdatering is uitgevoer.'))
            st.caption(t('Invite new users in Supabase Authentication first, then create their profiles before assigning permissions.',
                         'Nooi nuwe gebruikers eers via Supabase Authentication, skep hul profiele en ken dan toegangsregte toe.'))


def run():
    _css()
    _logo()
    lang=st.sidebar.radio('English / Afrikaans',['EN','AFR'],horizontal=True,key='skillie_lang',label_visibility='collapsed')
    t=lambda en,af:_t(lang,en,af)
    sb=_client()
    user=_user(sb)
    if user is None:
        st.markdown('<div class="skillie-hero"><h2>Skillie · Bethlehem Marathon Klub</h2><p>Sign in / Meld aan</p></div>',unsafe_allow_html=True)
        with st.form('skillie_login'):
            email=st.text_input(t('Email address','E-posadres'))
            password=st.text_input(t('Password','Wagwoord'),type='password')
            submit=st.form_submit_button(t('Sign in','Meld aan'),type='primary')
        if submit:
            try:
                sb.auth.sign_in_with_password({'email':email.strip(),'password':password})
                st.rerun()
            except Exception:
                st.error(t('Could not sign in. Check your details.', 'Kon nie aanmeld nie. Gaan jou besonderhede na.'))
        return
    try:
        data=sb.table('profiles').select('id,display_name,member_group,role,active').eq('id',str(user.id)).limit(1).execute().data or []
    except Exception:
        st.error(t('Member profile unavailable.', 'Ledeprofiel nie beskikbaar nie.'))
        return
    if not data or not data[0].get('active'):
        st.warning(t('Your account is not yet active.','Jou rekening is nog nie aktief nie.'))
        if st.button(t('Sign out','Meld af')):sb.auth.sign_out();st.rerun()
        return
    profile=data[0]
    st.sidebar.write('**'+escape(profile['display_name'])+'**')
    st.sidebar.caption(ROLE_LABELS.get(profile['role'],profile['role']))
    nav=['My year','Add a race','Search athletes','Leaderboards']
    if profile['role'] in ('committee','awards_admin','super_admin'):nav+=['Committee']
    nav_labels={'My year':t('My running year','My hardloopjaar'),
      'Add a race':t('➕ Add a race','➕ Voeg wedloop by'),
      'Search athletes':t('Search athletes','Soek atlete'),
      'Leaderboards':t('Leaderboards','Ranglyste'),
      'Committee':t('Committee','Komitee')}
    override=st.session_state.pop('skillie_nav_override',None)
    if override in nav:
        st.session_state['skillie_nav']=override
    page=st.sidebar.radio(t('Menu','Kieslys'),nav,format_func=lambda v:nav_labels[v],key='skillie_nav')
    if st.sidebar.button(t('Sign out','Meld af')):
        sb.auth.sign_out()
        st.rerun()
    st.markdown(f'<div class="skillie-hero"><h2>{escape(nav_labels[page])}</h2><p>{escape(profile["display_name"])} · {season_year(date.today())} · {escape(season_label(season_year(date.today())))}</p></div>',unsafe_allow_html=True)
    if page=='Committee': _committee(sb,lang,profile,str(user.id))
    else: _member_page(sb,profile,user,lang,page)
