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

from skillie_logic import CATEGORIES, FIXED_KM, season_year, season_label, display_time, derive_category, metrics, race_time_parts, club_champs_event
from club_awards_ui import render_club_awards
from skillie_v32_admin import render_members, render_new_season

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
    /* Explicitly style the nested BaseWeb input surfaces — the missing
       rule that left login and other text fields dark in the light theme. */
    .stApp [data-testid="stTextInput"] [data-baseweb="input"],
    .stApp [data-testid="stTextInput"] [data-baseweb="input"] > div,
    .stApp [data-testid="stTextInput"] [data-baseweb="base-input"],
    .stApp [data-testid="stTextInput"] [data-baseweb="base-input"] > div,
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] [data-baseweb="textarea"],
    .stApp [data-testid="stTextArea"] textarea {
      background-color:#FFFFFF!important;
      color:#29231F!important;
      -webkit-text-fill-color:#29231F!important;
    }
    .stApp [data-testid="stTextInput"] input::placeholder,
    .stApp [data-testid="stTextArea"] textarea::placeholder {
      color:#81746B!important;-webkit-text-fill-color:#81746B!important;
      opacity:1!important;
    }
    .stApp [data-testid="stTextInput"] [data-baseweb="input"],
    .stApp [data-testid="stTextArea"] [data-baseweb="textarea"] {
      border:1px solid #D9CCBC!important;
      border-radius:9px!important;
      box-shadow:none!important;
    }
    .stApp [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
    .stApp [data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within {
      border-color:#B74715!important;
      box-shadow:0 0 0 1px #B74715!important;
    }
    .stApp [data-testid="stTextInput"] button,
    .stApp [data-testid="stTextInput"] [data-baseweb="input"] button {
      background:#FFF5EA!important;color:#29231F!important;
    }
    .stApp [data-testid="stTextInput"] button svg {
      color:#29231F!important;stroke:#29231F!important;
    }

    .stApp [data-testid="stForm"]{background:#FFFCF7!important;border:1px solid #DFCFBF!important;border-radius:16px;padding:18px}
    .stApp [data-testid="stMetric"]{background:white!important;border:1px solid #E2D6C9;border-radius:15px;padding:15px}
    .stApp [data-testid="stMetricLabel"] *,.stApp [data-testid="stMetricValue"] *{color:#25201B!important}
    .stApp [data-testid="stMetricValue"]{color:#25201B!important}
    .stApp .stButton button[kind="primary"],.stApp [data-testid="stFormSubmitButton"] button{background:#B74715!important;color:white!important;border:0!important;font-weight:750!important}
    .stApp .stButton button[kind="primary"] *, .stApp [data-testid="stFormSubmitButton"] button *{color:white!important;-webkit-text-fill-color:white!important}
    .stApp [data-testid="stAlert"]{background:#FFF8E9!important;border:1px solid #D9BBA0!important;border-radius:12px!important}
    .stApp [data-testid="stAlert"] *{color:#322820!important;-webkit-text-fill-color:#322820!important;opacity:1!important}
    .stApp [data-testid="stAlert"] svg{stroke:#A54817!important}
    .stApp [data-testid="stButton"] button:not([kind="primary"]), .stApp [data-testid="stDownloadButton"] button {background:#FFFFFF!important;color:#25201B!important;border:1px solid #BEA995!important;font-weight:700!important}
    .stApp [data-testid="stButton"] button:not([kind="primary"]) *, .stApp [data-testid="stDownloadButton"] button * {color:#25201B!important;-webkit-text-fill-color:#25201B!important}
    .stApp [data-testid="stFormSubmitButton"] button {background:#B74715!important;color:#FFFFFF!important}
    .stApp [data-testid="stMarkdownContainer"] a{color:#994011!important}
    .stApp [data-baseweb="radio"] label,.stApp [data-baseweb="radio"] span{color:#29231F!important}
    .stApp [data-testid="stSelectbox"] label, .stApp [data-testid="stTextInput"] label{color:#29231F!important}
    .stApp [data-testid="stExpander"] summary, .stApp [data-testid="stExpander"] summary *{color:#29231F!important}
    .stApp [data-testid="stDataFrame"]{background:#fff!important;border-radius:12px;overflow:hidden}
    .skillie-hero{background:linear-gradient(120deg,#A63C18,#D95116,#F29A47);padding:22px 26px;border-radius:18px;margin:8px 0 20px;color:#FFF!important}
    .stApp [data-testid="stMarkdownContainer"] .skillie-hero *{color:#FFF!important;-webkit-text-fill-color:#FFF!important}
    .skillie-hero h2{margin:0;font-size:25px}.skillie-hero p{margin:5px 0 0;font-size:14px}
    .skillie-bingo{padding:13px;background:#FFFFFF;border:1px solid #DECDB9;border-radius:12px;text-align:center;margin:4px}
    .skillie-bingo b{font-size:15px;color:#2A241E}.skillie-bingo span{font-size:13px;color:#5E4C40}
    [data-testid="stSidebar"] [role="radiogroup"] label{background:#FFF!important;border:1px solid #D8C9B7;border-radius:11px;padding:9px!important}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#FFEADB!important;border-color:#C6511B!important}
    .stApp [data-testid="stTabs"] [role="tab"]{color:#29231F!important;background:white!important;border-radius:8px;padding:10px!important}
    .stApp [data-testid="stTabs"] [role="tab"][aria-selected="true"]{background:#F9E2D1!important;border-bottom:3px solid #B74715!important}
    /* Force light, readable Streamlit status/notification widgets across ALL views. */
    [data-testid="stAlert"], [data-testid="stNotification"],
    [data-testid="stNotificationContent"], [data-testid="stToast"]{
      background:#FFF9EE!important;color:#29231F!important;border:1px solid #D9BBA0!important;
    }
    [data-testid="stAlert"] :is(p,div,span,strong,li),
    [data-testid="stNotification"] :is(p,div,span,strong,li),
    [data-testid="stToast"] :is(p,div,span,strong,li){
      color:#29231F!important;opacity:1!important;-webkit-text-fill-color:#29231F!important;
    }
    [data-baseweb="popover"], [data-baseweb="menu"],
    [data-baseweb="select"] [role="listbox"], [role="listbox"]{
      background:#FFFCF7!important;color:#29231F!important;border:1px solid #DED0BF!important;
    }
    [role="listbox"] [role="option"], [data-baseweb="popover"] [role="option"]{
      background:#FFFCF7!important;color:#29231F!important;-webkit-text-fill-color:#29231F!important;
    }
    [role="listbox"] [role="option"]:hover,
    [role="listbox"] [aria-selected="true"]{
      background:#E6F0DC!important;color:#29231F!important;
    }
    .stApp [data-testid="stExpander"]{background:#FFFCF7!important;border:1px solid #D9CCBC!important;border-radius:12px}
    .stApp [data-testid="stExpander"] details,.stApp [data-testid="stExpander"] summary{background:#FFFCF7!important;color:#29231F!important}
    .stApp [data-testid="stNumberInput"] button,.stApp [data-testid="stDateInput"] button{
      background:#FFF!important;color:#29231F!important;border-color:#DCCFC1!important}
    .stApp [data-testid="stNumberInput"] button svg,.stApp [data-testid="stDateInput"] button svg{
      stroke:#29231F!important}
    [data-baseweb="popover"] li,[role="listbox"] li,[role="listbox"] *{
      color:#29231F!important;-webkit-text-fill-color:#29231F!important}
    
    .skillie-bingo {min-height:142px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:7px;background:#FFF!important}
    .skillie-bingo.is-done {background:#FFF5EA!important;border-color:#F0C7A1!important}
    .skillie-bingo .bingo-mark {font-size:40px!important;line-height:1!important;font-weight:900!important;color:#D95116!important}
    .skillie-bingo .bingo-mark.is-empty {color:#B8AEA4!important}
    .skillie-bingo .bingo-category {font-size:16px!important;font-weight:750!important;color:#29231F!important}
    .skillie-bingo .bingo-count {font-size:14px!important;color:#59483B!important}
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
    online=_all(lambda:sb.table('race_results').select('id,member_id,race_name,race_date,season_year,race_category,discipline,distance_km,finish_seconds,comrades_finish_number,status,created_at,import_source_ref').eq('member_id',user_id))
    historic=[]
    athletes=sb.table('bmk_athletes').select('id').eq('auth_user_id',user_id).execute().data or []
    if athletes:
        historic=_all(lambda:sb.table('bmk_historical_results').select('id,source_ref,race_name,race_date,season_year,race_category,distance_km,finish_seconds,status').eq('athlete_id',athletes[0]['id']))
    promoted={str(r['import_source_ref']) for r in online if r.get('import_source_ref')}
    history=[dict(r,discipline='Trail' if r.get('race_category')=='Buite Sport' else 'Road') for r in historic if r['source_ref'] not in promoted]
    return online+history



def _edit_online_race(sb,entries,user_id,lang,is_committee=False):
    """Edit/delete an app-created race; SQL column permissions and RLS enforce who may."""
    t=lambda en,af:_t(lang,en,af)
    if not entries:
        st.info(t('No editable app entries.','Geen wysigbare app-inskrywings nie.'))
        return
    by_id={str(r['id']):r for r in entries if not str(r.get('id','')).startswith('historical:')}
    if not by_id:return
    selected=st.selectbox(t('Choose race to correct','Kies wedloop om reg te stel'),list(by_id),
                          format_func=lambda x:f"{by_id[x].get('race_name','—')} · {by_id[x].get('race_date') or '—'} · {display_time(by_id[x].get('finish_seconds'))}",
                          key='v32_edit_race_'+('committee' if is_committee else 'self'))
    r=by_id[selected]
    current_cat=derive_category(r)
    with st.form('v32_edit_race_form_'+('committee' if is_committee else 'self')):
        name=st.text_input(t('Race name','Wedloopnaam'),value=r.get('race_name') or '')
        existing_date=date.fromisoformat(str(r.get('race_date') or date.today())[:10])
        when=st.date_input(t('Race date','Wedloopdatum'),value=existing_date,max_value=date.today())
        category=st.selectbox(t('Race category','Wedloopkategorie'),CATEGORIES,
            index=CATEGORIES.index(current_cat) if current_cat in CATEGORIES else len(CATEGORIES)-1)
        km=st.number_input(t('Distance (km)','Afstand (km)'),min_value=0.1,max_value=1000.0,
                           value=float(r.get('distance_km') or FIXED_KM.get(category,10.0)),step=0.1)
        discipline=st.selectbox(t('Race type','Wedlooptipe'),['Road','Trail','Cross-country','Track','Other'],
            index=(['Road','Trail','Cross-country','Track','Other'].index(r.get('discipline'))
                   if r.get('discipline') in ['Road','Trail','Cross-country','Track','Other'] else 0))
        hours,minutes,seconds=race_time_parts(r.get('finish_seconds'))
        st.markdown('**'+t('Finishing time','Eindtyd')+'**')
        a,b,c=st.columns(3)
        h=a.number_input(t('Hours','Ure'),0,240,value=hours,key='v32_edit_h_'+selected)
        m=b.number_input(t('Minutes','Minute'),0,59,value=minutes,key='v32_edit_m_'+selected)
        s=c.number_input(t('Seconds','Sekondes'),0,59,value=seconds,key='v32_edit_s_'+selected)
        ordinal=st.number_input(t('Comrades lifetime finish number (0 if unknown/not Comrades)',
                                  'Comrades-voltooiingsnommer (0 indien onbekend/nie Comrades)'),
                                  min_value=0,max_value=200,value=int(r.get('comrades_finish_number') or 0))
        save=st.form_submit_button(t('Save correction','Stoor regstelling'),type='primary')
    if save:
        secs=int(h)*3600+int(m)*60+int(s)
        if not name.strip() or secs<=0:
            st.error(t('Enter a race name and valid finishing time.','Vul ’n wedloopnaam en geldige eindtyd in.'))
        else:
            payload={'race_name':name.strip(),'race_date':when.isoformat(),
                     'season_year':season_year(when),'race_category':category,
                     'discipline':discipline,'distance_km':float(km),
                     'finish_seconds':secs,
                     'comrades_finish_number':int(ordinal) if category=='Comrades' and ordinal else None}
            try:
                q=sb.table('race_results').update(payload).eq('id',selected)
                if not is_committee:q=q.eq('member_id',user_id)
                q.execute()
                st.success(t('Race updated.','Wedloop opgedateer.'));st.rerun()
            except Exception:
                st.error(t('Could not update race. Check the V3.2 database migration.',
                           'Kon nie wedloop wysig nie. Kontroleer die V3.2-databasisopdatering.'))
    st.divider()
    remove=st.checkbox(t('I understand that deleting this race will remove it from my results and rankings.',
                          'Ek verstaan dat die verwydering die wedloop uit uitslae en ranglyste haal.'),
                       key='v32_delete_check_'+('committee' if is_committee else 'self'))
    if st.button(t('Delete selected race','Verwyder gekose wedloop'),disabled=not remove,
                 key='v32_delete_race_'+('committee' if is_committee else 'self')):
        try:
            q=sb.table('race_results').delete().eq('id',selected)
            if not is_committee:q=q.eq('member_id',user_id)
            q.execute()
            st.success(t('Race deleted.','Wedloop verwyder.'));st.rerun()
        except Exception:
            st.error(t('Could not delete race. Check the V3.2 database migration.',
                       'Kon nie wedloop verwyder nie. Kontroleer die V3.2-databasisopdatering.'))


def _edit_historical_race(sb,entries,lang):
    t=lambda en,af:_t(lang,en,af)
    if not entries:return
    look={str(r['id']).removeprefix('historical:'):r for r in entries
          if str(r.get('id','')).startswith('historical:')}
    if not look:return
    chosen=st.selectbox(t('Historical race','Historiese wedloop'),list(look),
                        format_func=lambda x:f"{look[x].get('athlete','—')} · {look[x].get('race_name','—')}")
    r=look[chosen]
    with st.form('v32_fix_history'):
        name=st.text_input(t('Race name','Wedloopnaam'),value=r.get('race_name') or '')
        cat=derive_category(r)
        category=st.selectbox(t('Race category','Wedloopkategorie'),CATEGORIES,
                              index=CATEGORIES.index(cat) if cat in CATEGORIES else len(CATEGORIES)-1)
        km=st.number_input(t('Distance (km)','Afstand (km)'),min_value=0.0,max_value=1000.0,
                           value=float(r.get('distance_km') or 0.0),step=0.1)
        h,m,s=race_time_parts(r.get('finish_seconds'))
        st.caption(t('Enter 0:0:0 if finishing time is unknown.','Vul 0:0:0 in indien die eindtyd onbekend is.'))
        a,b,c=st.columns(3)
        hh=a.number_input(t('Hours','Ure'),0,240,value=h)
        mm=b.number_input(t('Minutes','Minute'),0,59,value=m)
        ss=c.number_input(t('Seconds','Sekondes'),0,59,value=s)
        save=st.form_submit_button(t('Save historical correction','Stoor historiese regstelling'),type='primary')
    if save:
        try:
            secs=int(hh)*3600+int(mm)*60+int(ss)
            sb.table('bmk_historical_results').update({'race_name':name.strip() or None,
                'race_category':category,'distance_km':km or None,
                'finish_seconds':secs or None}).eq('id',chosen).execute()
            st.success(t('Historical result corrected.','Historiese uitslag reggestel.'));st.rerun()
        except Exception:
            st.error(t('Could not correct historical result. Please run the V3.2 SQL migration.',
                       'Kon nie historiese uitslag regstel nie. Voer die V3.2 SQL-opdatering uit.'))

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
            comrades_no=None
            if category=='Comrades':
                st.caption(t('Optional: which lifetime Comrades finish was this? Enter 10, 20 or 30 if this is your milestone. Leave 0 if unsure.',
                             'Opsioneel: watter Comrades-voltooiing in jou leeftyd is dit? Tik 10, 20 of 30 indien van toepassing. Laat op 0 indien onseker.'))
                ordinal=st.number_input(t('Lifetime Comrades finish number (0 = unknown)','Comrades-voltooiingsnommer (0 = onbekend)'),
                                        min_value=0,max_value=200,value=0,step=1)
                comrades_no=int(ordinal) if ordinal>0 else None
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
                        'distance_km':float(distance),'finish_seconds':seconds,'status':'Approved','comrades_finish_number':comrades_no}).execute()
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
    years=sorted(set([season_year(date.today()),2026]+[int(r['season_year']) for r in rows if r.get('season_year')]),reverse=True)
    year=st.selectbox(t('My season','My seisoen'),years,format_func=lambda y:f'{y} · {season_label(y)}',key='member_season')
    relevant=[r for r in rows if int(r.get('season_year') or 0)==year]
    if year==2026 and not relevant:
        st.caption(t('If your 2026 races are missing, the committee may still need to link your historical athlete record to this login. The Excel results do not need importing again.',
                     'As jou 2026-uitslae ontbreek, moet die komitee moontlik nog jou historiese atleetrekord met hierdie aanmelding koppel. Die Excel-uitslae hoef nie weer ingevoer te word nie.'))
    if st.button(t('➕ Add a race result','➕ Voeg ’n wedloopuitslag by'),key='home_add_race_top',type='primary',use_container_width=True):
        st.session_state['skillie_nav_override']='Add a race'
        st.rerun()
    if year==2026:
        st.info(t('2026 Excel results are displayed as provisional records, including their recorded finishing times. Missing details are shown as not recorded.',
                  'Die 2026 Excel-uitslae word as voorlopige rekords vertoon, insluitend aangetekende eindtye. Ontbrekende besonderhede word so aangedui.'))
    summary=metrics(relevant,year)
    a,b,c=st.columns(3)
    a.metric(t('Races completed','Wedlope voltooi'),summary['races'])
    b.metric(t('Total race distance','Totale wedloopafstand'),f'{summary["km"]:,.1f} km')
    c.metric(t('Total race time','Totale wedlooptyd'),display_time(summary['seconds']))
    if summary['timed_races']!=summary['races']:
        st.caption(t(f'Total time includes {summary["timed_races"]} races with recorded finishing times.',
                     f'Totale tyd sluit {summary["timed_races"]} wedlope met aangetekende eindtye in.'))
    st.subheader(t('My race bingo','My wedloop-bingo'))
    st.caption(t('An orange tick means you have completed at least one race in that category. Keep adding as many as you like!',
                 '’n Oranje regmerkie beteken jy het minstens een wedloop in daardie kategorie voltooi. Hou aan om soveel as moontlik by te voeg!'))
    cols=st.columns(3)
    for i,cat in enumerate(CATEGORIES[:6]):
        item=summary['categories'].get(cat,{'count':0})
        n=item['count']
        with cols[i%3]:
            st.markdown(f'<div class="skillie-bingo {"is-done" if n else ""}">'
                        f'<span class="bingo-mark {"" if n else "is-empty"}">{"✓" if n else "○"}</span>'
                        f'<span class="bingo-category">{escape(cat)}</span>'
                        f'<span class="bingo-count">{n} {t("race(s)","wedloop(e)")}</span></div>',
                        unsafe_allow_html=True)
    _leaderboards(sb,lang,year=year,viewer_name=profile.get('display_name',''),compact=True)
    st.subheader(t('My race results','My wedloopuitslae'))
    search=st.text_input(t('Search my races','Soek my wedlope'),key='my_race_search')
    filtered=[r for r in relevant if search.casefold() in str(r.get('race_name') or '').casefold()]
    _results_table(filtered,lang)
    if filtered:
        st.download_button(t('Download my results (CSV)','Laai my uitslae af (CSV)'),
                           _csv_bytes(_results_table_as_df(filtered,lang)),f'my_races_{year}.csv','text/csv')
    own_races=[r for r in relevant if str(r.get('member_id'))==str(user.id)
               and r.get('import_source_ref') is None and not str(r.get('id','')).startswith('historical:')]
    if own_races:
        with st.expander(t('✏️ Correct or delete one of my races','✏️ Wysig of verwyder een van my wedlope')):
            _edit_online_race(sb,own_races,str(user.id),lang,is_committee=False)
    st.caption(t('2026 Excel results remain labelled Imported. For corrections to historical records, contact the committee.',
                 '2026 Excel-rekords bly gemerk as Ingevoer. Kontak die komitee vir regstellings.'))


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


def _leaderboards(sb,lang,year=None,viewer_name='',compact=False):
    """Signed-in member leaderboard. Rankings returned by a narrow Supabase RPC."""
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('🏆 Club leaderboards','🏆 Klubranglyste'))
    if year is None:
        try:
            seasons=sb.table('bmk_seasons').select('season_year').execute().data or []
            choices=sorted({season_year(date.today()),2026}|{int(r['season_year']) for r in seasons},reverse=True)
        except Exception:
            choices=[season_year(date.today()),2026]
        year=st.selectbox(t('Running season','Hardloopseisoen'),choices,
                          format_func=lambda y:f'{y} · {season_label(y)}',key='leader_year')
    st.caption(t('2026 Excel rankings are provisional. A blank current season means no results have been recorded yet.',
                 '2026 Excel-ranglyste is voorlopig. ’n Leë huidige seisoen beteken nog geen uitslae is aangeteken nie.')
               if int(year)==2026 else
               t('Friendly competition from logged races. Official awards remain subject to club rules.',
                 'Vriendelike kompetisie uit aangetekende wedlope. Amptelike pryse bly onderhewig aan klubreëls.'))
    labels={
      'distance_10':t('Fastest 10 km','Vinnigste 10 km'),
      'distance_21':t('Fastest 21.1 km','Vinnigste 21,1 km'),
      'distance_42':t('Fastest 42.2 km','Vinnigste 42,2 km'),
      'sportsman':t('Sportsman of the Year','Sportman van die Jaar'),
      'sportswoman':t('Sportswoman of the Year','Sportvrou van die Jaar'),
      'half_marathons':t('Most half marathons','Meeste halfmarathons'),
      'comrades_men':t('Comrades — Men','Comrades — Mans'),
      'comrades_women':t('Comrades — Women','Comrades — Vroue'),
      'most_km':t('Most kilometres','Meeste kilometers'),
      'most_races':t('Most races completed','Meeste wedlope voltooi'),
      'active_months':t('Most active months (dated results)','Meeste aktiewe maande (gedateerde uitslae)'),
      'outdoor_races':t('Most trail / outdoor races','Meeste roete- / buitesportwedlope'),
      'outdoor_km':t('Most trail / outdoor kilometres','Meeste roete- / buitesportkilometers'),
      'marathons':t('Most marathons','Meeste marathons'),
      'ultras':t('Most ultra races','Meeste ultrawedlope'),
      'club_champs_entries':t('Club Champs participation','Klubkampioenskap-deelname'),
      'comrades_10':t('Comrades 10th finish','Comrades 10de voltooiing'),
      'comrades_20':t('Comrades 20th finish','Comrades 20ste voltooiing'),
      'comrades_30':t('Comrades 30th finish','Comrades 30ste voltooiing')
    }
    category=st.selectbox(t('Select leaderboard','Kies ranglys'),list(labels),
                          format_func=lambda v:labels[v],key='skillie_lb_category'+('_home' if compact else '_full'))
    try:
        if category.startswith('comrades_') and category[-2:] in ('10','20','30'):
            entries=sb.rpc('bmk_member_milestones',{'target_season':int(year)}).execute().data or []
            number=int(category.rsplit('_',1)[-1])
            just_this=[r for r in entries if int(r.get('milestone_number') or 0)==number]
            ranked=[{'rank_no':i+1,'display_name':r.get('display_name'),'finish_time':None}
                    for i,r in enumerate(just_this)]
        else:
            raw=sb.rpc('bmk_member_leaderboard',{'target_season':int(year)}).execute().data or []
            ranked=[r for r in raw if r.get('award_key')==category]
    except Exception:
        st.error(t('Could not load the leaderboard. Check that the V3.1 database update has been run.',
                   'Kon nie ranglys laai nie. Bevestig dat die V3.1-databasisopdatering uitgevoer is.'))
        return
    if category=='club_champs_entries':
        st.caption(t('Participation in Surrender Hill, MadMac, Mielie Maraton – Welkom and Ke Moja. This is NOT the official Club Champs winner calculation.',
                     'Deelname aan Surrender Hill, MadMac, Mielie Maraton – Welkom en Ke Moja. Dit is NIE die amptelike Klubkampioenskap-wennerberekening nie.'))
    if category=='active_months' and int(year)==2026:
        st.caption(t('Most 2026 Excel race dates were not recorded, so monthly consistency rankings may be incomplete.',
                     'Die meeste 2026 Excel-wedloopdatums ontbreek, dus kan maandelikse konsekwentheid onvolledig wees.'))
    if not ranked:
        st.info(t('No results in this ranking yet. Try another category or the 2026 season.',
                  'Nog geen resultate in hierdie ranglys nie. Probeer ’n ander kategorie of die 2026-seisoen.'))
        return
    ranked.sort(key=lambda r:int(r.get('rank_no') or 999999))
    is_timed=category.startswith('distance_') or category in ('comrades_men','comrades_women')
    shown=ranked[:5] if compact else ranked
    for r in shown:
        name=escape(str(r.get('display_name') or '—'))
        pos=int(r.get('rank_no') or 0)
        when=escape(str(r.get('finish_time') or '')) if is_timed else ''
        person=bool(viewer_name and str(r.get('display_name','')).strip().casefold()==viewer_name.strip().casefold())
        bg='#EBF4E4' if person else '#FFFFFF'
        border='#6C974D' if person else '#E3D6C9'
        st.markdown(f'<div style="display:flex;align-items:center;gap:12px;background:{bg};border:1px solid {border};border-radius:13px;padding:12px 15px;margin:6px 0;color:#27231E">'
                    f'<span style="font-weight:800;color:#AE4516;min-width:28px">{pos}</span>'
                    f'<span style="font-weight:650;flex:1;color:#27231E">{name}</span>'
                    f'<span style="font-weight:750;color:#27231E">{when}</span></div>',unsafe_allow_html=True)
    if compact:
        own=next((r for r in ranked if viewer_name and str(r.get('display_name','')).strip().casefold()==viewer_name.strip().casefold()),None)
        if own and own not in shown:
            when=f" · {escape(str(own.get('finish_time') or ''))}" if is_timed else ''
            st.success(t(f'Your position: #{own["rank_no"]}',f'Jou plek: #{own["rank_no"]}')+when)
        with st.expander(t('See full leaderboard','Sien volle ranglys')):
            st.dataframe(pd.DataFrame([{
                t('Place','Plek'):r['rank_no'], t('Athlete','Atleet'):r['display_name'],
                **({t('Finish time','Eindtyd'):r.get('finish_time') or '—'} if is_timed else {})
              } for r in ranked]),hide_index=True,use_container_width=True)
    else:
        st.download_button(t('Download this ranking (CSV)','Laai hierdie ranglys af (CSV)'),
                           _csv_bytes(pd.DataFrame(ranked)), f'skillie_ranking_{year}_{category}.csv','text/csv')


def _committee_rows(sb):
    profiles=_all(lambda:sb.table('profiles').select('id,display_name,member_group,age_category,role,active'))
    athlete_dir=_all(lambda:sb.table('bmk_athletes').select('id,display_name,auth_user_id,identity_status'))
    memberships=_all(lambda:sb.table('bmk_season_memberships').select('athlete_id,season_year,member_group,membership_status'))
    online=_all(lambda:sb.table('race_results').select('id,member_id,race_name,race_date,season_year,race_category,discipline,distance_km,finish_seconds,comrades_finish_number,status,created_at,import_source_ref'))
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


def _athlete_summary(rows,lang):
    """Familiar spreadsheet-style one-row-per-athlete overview."""
    t=lambda en,af:_t(lang,en,af)
    persons={}
    for r in rows:
        key=str(r.get('member_id') or r.get('athlete') or '')
        if key not in persons:
            persons[key]={'athlete':r.get('athlete') or 'Unknown','group':r.get('group') or 'ANDER',
                          'races':0,'km':0.0,'seconds':0,'timed':0,'categories':{}}
        p=persons[key]
        p['races']+=1
        try:p['km']+=float(r.get('distance_km') or 0)
        except (TypeError,ValueError):pass
        try:secs=int(r.get('finish_seconds') or 0)
        except (TypeError,ValueError):secs=0
        if secs>0:p['seconds']+=secs;p['timed']+=1
        cat=derive_category(r)
        slot=p['categories'].setdefault(cat,{'n':0,'best':None})
        slot['n']+=1
        if secs>0 and (slot['best'] is None or secs<slot['best']):slot['best']=secs
    output=[]
    for p in sorted(persons.values(),key=lambda r:r['athlete'].casefold()):
        row={t('Athlete','Atleet'):p['athlete'],t('Group','Groep'):p['group'],
             t('Races','Wedlope'):p['races'],t('Total km','Totale km'):round(p['km'],1),
             t('Recorded race time','Aangetekende wedlooptyd'):display_time(p['seconds']) if p['timed'] else '—'}
        for cat in CATEGORIES[:6]:
            value=p['categories'].get(cat)
            row[cat]=(f"{value['n']} · {display_time(value['best'])}" if value and value['best'] else
                      f"{value['n']} · —" if value else '—')
        output.append(row)
    return pd.DataFrame(output)


def _committee(sb,lang,profile,user_id):
    """Three clear committee tasks: results, awards and members."""
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('Committee · Club results','Komitee · Klubuitslae'))
    st.caption(t('Search the results just like a spreadsheet. Download what you need for prize-giving.',
                 'Soek deur die uitslae soos in ’n sigblad. Laai af wat julle vir prysuitdeling nodig het.'))
    try:
        rows,profiles,athletes,memberships,history,online=_committee_rows(sb)
    except Exception:
        st.error(t('Could not load club results.','Kon nie klubuistlae laai nie.'))
        return
    choices=[t('1 · Results','1 · Uitslae'),t('2 · Awards','2 · Pryse'),
             t('3 · Members','3 · Lede'),t('4 · New season','4 · Nuwe seisoen')]
    chosen=st.radio(t('What do you need to do?','Wat wil jy doen?'),choices, horizontal=True,
                    key='cm_simple_area')
    years=sorted({season_year(date.today()),2026}|{int(r['season_year']) for r in rows if r.get('season_year')},reverse=True)
    years_with_data=sorted({int(r['season_year']) for r in rows if r.get('season_year')},reverse=True)
    default_year=(season_year(date.today()) if any(int(r.get('season_year') or 0)==season_year(date.today()) for r in rows)
                  else (years_with_data[0] if years_with_data else season_year(date.today())))
    if chosen==choices[0]:
        a,b=st.columns([1,2])
        yr=a.selectbox(t('Running season','Hardloopseisoen'),years,index=years.index(default_year),
                       format_func=lambda y:f'{y} · {season_label(y)}',key='cm_simple_year')
        term=b.text_input(t('Find a runner or race','Soek atleet of wedloop'),placeholder=t('Type a name or race…','Tik ’n naam of wedloop…'),key='cm_simple_search')
        with st.expander(t('Optional filters · distance, group and race','Opsionele filters · afstand, groep en wedloop')):
            a,b,c=st.columns(3)
            category=a.selectbox(t('Distance','Afstand'),['All']+list(CATEGORIES),key='cm_simple_cat')
            group=b.selectbox(t('Group','Groep'),['All','MANS','VROUE','ANDER'],key='cm_simple_group')
            race_options=['All']+sorted({r.get('race_name') for r in rows if int(r.get('season_year') or 0)==yr and r.get('race_name')})
            race=c.selectbox(t('Race','Wedloop'),race_options,key='cm_simple_race')
        matched=[r for r in rows if int(r.get('season_year') or 0)==yr
                 and (not term.strip() or term.casefold() in str(r.get('athlete') or '').casefold()
                      or term.casefold() in str(r.get('race_name') or '').casefold())
                 and (category=='All' or derive_category(r)==category)
                 and (group=='All' or r.get('group')==group)
                 and (race=='All' or r.get('race_name')==race)]
        # Familiar summary with best finishing time and race count per distance.
        people={str(r.get('member_id') or '') for r in matched}
        a,b,c=st.columns(3)
        a.metric(t('Athletes','Atlete'),len(people))
        b.metric(t('Race results','Wedloopuitslae'),len(matched))
        c.metric(t('Finishing times recorded','Eindtye aangeteken'),sum(r.get('finish_seconds') is not None for r in matched))
        if yr==2026:
            st.info(t('2026 Excel records are included in this view. Imported entries are provisional, not independently checked. Missing times appear as “Not recorded”.',
                      '2026 Excel-rekords word hier ingesluit. Ingevoerde uitslae is voorlopig en nie onafhanklik bevestig nie. Ontbrekende tye word aangedui.'))
        table_choice=st.radio(t('How would you like to see the results?','Hoe wil jy die uitslae sien?'),
                              [t('By athlete (Excel-style)','Per atleet (Excel-styl)'),t('Every race & finishing time','Elke wedloop en eindtyd')],
                              horizontal=True,key='cm_simple_table_mode')
        if table_choice==t('By athlete (Excel-style)','Per atleet (Excel-styl)'):
            shown=_athlete_summary(matched,lang)
            if shown.empty:st.info(t('No matching results.','Geen ooreenstemmende uitslae nie.'))
            else:st.dataframe(shown,hide_index=True,use_container_width=True)
            name=f'skillie_athletes_{yr}.csv'
        else:
            shown=_results_table(matched,lang,True)
            name=f'skillie_races_{yr}.csv'
        st.download_button(t('⬇ Download this table (Excel-friendly CSV)','⬇ Laai hierdie tabel af (CSV vir Excel)'),
                           _csv_bytes(shown),name,'text/csv',type='primary',use_container_width=True)
        with st.expander(t('✏️ Correct an entered race (optional)','✏️ Maak ’n wedloopinskrywing reg (opsioneel)')):
            online_edit=[r for r in matched if r.get('source_kind')=='Online'
                         and r.get('import_source_ref') is None]
            _edit_online_race(sb,online_edit,user_id,lang,is_committee=True)
        if profile['role'] in ('committee','super_admin'):
            with st.expander(t('Correct a 2026 Excel result (optional)','Korrigeer ’n 2026 Excel-uitslag (opsioneel)')):
                _edit_historical_race(sb,[r for r in matched if r.get('source_kind')=='Historical'],lang)
        with st.expander(t('Download full club archive (ZIP)','Laai volledige klubargief af (ZIP)')):
            st.caption(t('For committee use only. Includes member names and full race histories.',
                         'Slegs vir komiteegebruik. Sluit lede se name en volledige wedloopgeskiedenis in.'))
            tables={'All_results':_results_table_as_df(rows,lang,True).to_dict('records'),
                    'Athlete_directory':athletes,'Season_memberships':memberships,
                    'Historical_results':history,'Online_results':online}
            st.download_button(t('Download full archive','Laai volle argief af'),
                               _zip_exports(tables),'skillie_committee_export.zip','application/zip')
    elif chosen==choices[1]:
        yr=st.selectbox(t('Awards season','Prysseisoen'),years,index=years.index(default_year),
                        format_func=lambda y:f'{y} · {season_label(y)}',key='cm_awards_simple_year')
        st.info(t('Rankings are suggestions to help the committee. Imported 2026 results are included provisionally; verify identities and incomplete records before awarding winners.',
                  'Ranglyste is voorstelle vir die komitee. Ingevoerde 2026-uitslae tel voorlopig; bevestig identiteite en onvolledige rekords voor wenners aangewys word.'))
        award_view=st.radio(t('What would you like to see?','Wat wil jy sien?'),
            [t('Leaderboard rankings','Ranglyste'),
             t('Award calculations for prize-giving','Prysberekeninge vir die prysuitdeling')],
            horizontal=True,key='v32_committee_awards_view')
        if award_view==t('Leaderboard rankings','Ranglyste'):
            _leaderboards(sb,lang,year=yr,compact=False)
        else:
            preview=[]
            for item in rows:
                r=dict(item)
                if int(r.get('season_year') or 0)==2026 and r.get('status')=='Imported' and r.get('source_kind')=='Historical':
                    r['status']='Approved'  # Preview ONLY, not written to Supabase.
                    r['provisional_2026']=True
                preview.append(r)
            render_club_awards(sb,_df(preview),profiles,user_id,lang,yr)
    elif chosen==choices[2]:
        render_members(sb,lang,profile['role'])
        if profile['role']=='super_admin':
            with st.expander(t('Advanced: change committee access levels','Gevorderd: verander komiteetoegang')):
                st.markdown('#### '+t('Access rights','Toegangsregte'))
                options={str(p['id']):p for p in profiles if str(p['id'])!=user_id}
                if options:
                    target=st.selectbox(t('User','Gebruiker'),list(options),
                                        format_func=lambda uid:f"{options[uid]['display_name']} ({ROLE_LABELS.get(options[uid]['role'],options[uid]['role'])})",key='cm_role_target')
                    role=st.selectbox(t('Access level','Toegangsvlak'),list(ROLE_LABELS),
                                      format_func=lambda r:ROLE_LABELS[r],key='cm_role_new')
                    confirmed=st.checkbox(t('I confirm this person needs these permissions.','Ek bevestig hierdie persoon benodig hierdie regte.'),key='cm_role_confirm')
                    if st.button(t('Save access rights','Stoor toegangsregte'),type='primary',disabled=not confirmed):
                        try:
                            sb.rpc('bmk_set_user_role',{'target_user':target,'new_role':role}).execute()
                            st.success(t('Access level updated.','Toegangsregte opgedateer.'));st.rerun()
                        except Exception:
                            st.error(t('Could not save access level.','Kon nie toegangsregte stoor nie.'))
                st.caption(t('Normal members do not see role controls. Account creation and password resets are above.',
                             'Gewone lede sien nie toegangsregte nie. Rekeninge en wagwoorde word hierbo bestuur.'))
    else:
        render_new_season(sb,lang,profile['role'])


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
    nav=['My year','Add a race']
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
