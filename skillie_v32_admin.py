"""Simple member and season administration for Skillie V3.2.

Administrative Auth API operations are invoked only from a Streamlit server
session whose LIVE Supabase profile role is super_admin. An optional secret
admin API key is read from Streamlit Secrets, never returned to the browser.
No passwords are persisted in Skillie's database or written to logs.
"""
from datetime import date
import re
import pandas as pd
import streamlit as st
from supabase import create_client
from supabase.lib.client_options import ClientOptions
from skillie_logic import season_year, season_label
from season_logic import rollover_candidates


def _t(lang,en,af):
    return af if lang=='AFR' else en


def _admin_client():
    key=st.secrets.get('BMK_SUPABASE_ADMIN_KEY')
    if not key:
        return None
    return create_client(st.secrets['BMK_SUPABASE_URL'],key,
        options=ClientOptions(auto_refresh_token=False,persist_session=False))


def _list(sb,table,cols='*'):
    all_rows=[]
    for start in range(0,10000,1000):
        rows=sb.table(table).select(cols).range(start,start+999).execute().data or []
        all_rows.extend(rows)
        if len(rows)<1000: return all_rows
    raise RuntimeError('Too many rows to display')


def _member_row(a,m):
    return {'Athlete / Atleet':a.get('display_name','—'),
            'Group / Groep':m.get('member_group','ANDER'),
            'Membership / Lidmaatskap':m.get('membership_status','pending'),
            'Login / Aanmelding':'Yes / Ja' if a.get('auth_user_id') else 'No / Nee'}


def _admin_create_member(sb,lang,year,athletes):
    t=lambda en,af:_t(lang,en,af)
    st.markdown('### '+t('Create a member login','Skep ’n lid se aanmelding'))
    admin=_admin_client()
    if admin is None:
        st.info(t('To create accounts from Skillie, add BMK_SUPABASE_ADMIN_KEY to Streamlit Secrets. Until then, existing Supabase logins continue to work.',
                  'Om rekeninge in Skillie te skep, voeg BMK_SUPABASE_ADMIN_KEY by Streamlit Secrets. Bestaande aanmeldings werk intussen steeds.'))
        return
    unlinked={str(a['id']):a for a in athletes if not a.get('auth_user_id')}
    # Outside the form: changing New/Returning must immediately show the
    # correct identity selector. Streamlit form controls do not rerun on change.
    mode=st.radio(t('Is this person already in the athlete directory?','Is die persoon reeds in die atleetregister?'),
                  ['New','Existing'],horizontal=True,
                  format_func=lambda m:t('New member','Nuwe lid') if m=='New' else t('Returning / imported member','Terugkerende / ingevoerde lid'),
                  key='v32_create_member_type')
    athlete_id=None
    if mode=='Existing' and unlinked:
        athlete_id=st.selectbox(t('Existing athlete','Bestaande atleet'),list(unlinked),
            format_func=lambda k:f"{unlinked[k]['display_name']} · {unlinked[k].get('initial_source_member_ref') or 'manual'}",
            key='v32_existing_athlete')
    elif mode=='Existing':
        st.caption(t('No unlinked athletes currently available.','Geen ongekoppelde atlete beskikbaar nie.'))
    with st.form('v32_create_member'):
        name=st.text_input(t('Full name','Volle naam'),max_chars=160,
                           help=t('Use the name on the club roster.','Gebruik die naam op die klubledelys.'))
        email=st.text_input(t('Member email address','Lid se e-posadres'))
        password=st.text_input(t('Initial password (kept until changed by an admin)','Aanvangswagwoord (bly geldig tot administrateur dit verander)'),type='password')
        group=st.selectbox(t('Member group','Ledegroep'),['MANS','VROUE','ANDER'])
        agreed=st.checkbox(t('I checked the member name and email against the club list.',
                             'Ek het die naam en e-pos teen die klublys nagegaan.'))
        create=st.form_submit_button(t('Create login','Skep aanmelding'),type='primary')
    if not create:return
    if not agreed or not name.strip() or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email.strip()):
        st.error(t('Check the member name, email and club membership confirmation.',
                   'Gaan die lid se naam, e-pos en klubbevestiging na.'))
        return
    if len(password)<8:
        st.error(t('Use an initial password of at least 8 characters.',
                   'Gebruik ’n aanvangswagwoord van ten minste 8 karakters.'))
        return
    if mode=='Existing' and not athlete_id:
        st.error(t('Choose the returning athlete first.','Kies eers die terugkerende atleet.'))
        return
    created_uid=None
    try:
        r=admin.auth.admin.create_user({'email':email.strip().lower(),
                                        'password':password,'email_confirm':True})
        if not r or not r.user: raise RuntimeError('Authentication provider did not return a user')
        created_uid=str(r.user.id)
        admin.table('profiles').upsert({'id':created_uid,'display_name':name.strip(),
            'member_group':group,'role':'member','active':True},on_conflict='id').execute()
        if mode=='Existing':
            # Exact athlete is selected explicitly by the administrator; NEVER match
            # identities automatically from a duplicate or partial name.
            linked=admin.table('bmk_athletes').update({'auth_user_id':created_uid,
                'identity_status':'verified','display_name':name.strip()}).eq('id',athlete_id).is_('auth_user_id','null').execute().data or []
            if not linked:raise RuntimeError('Could not link selected athlete')
            selected_id=athlete_id
        else:
            athletes_created=admin.table('bmk_athletes').insert({
                'display_name':name.strip(),'identity_status':'verified',
                'auth_user_id':created_uid}).execute().data or []
            if not athletes_created: raise RuntimeError('Could not create athlete entry')
            selected_id=athletes_created[0]['id']
        admin.table('bmk_season_memberships').upsert({
            'season_year':int(year),'athlete_id':selected_id,
            'member_group':group,'membership_status':'active'
        },on_conflict='season_year,athlete_id').execute()
        st.success(t('Member created. Share the login details privately with the athlete. No first-login password change is required.',
                     'Lid geskep. Deel die aanmeldbesonderhede privaat. Geen verpligte wagwoordverandering nie.'))
        st.caption(t('The original password is not stored in Skillie and cannot be displayed again. You can reset it below.',
                     'Die oorspronklike wagwoord word nie in Skillie gestoor nie. Jy kan dit hieronder herstel.'))
    except Exception:
        if created_uid:
            st.error(t('Authentication account created, but club setup did not finish. Do not retry with the same email; ask the administrator to reconcile this account first.',
                       'Aanmeldrekening geskep, maar klubopstelling nie voltooi nie. Moenie met dieselfde e-pos weer probeer nie; herstel eers die rekening.'))
        else:
            st.error(t('Could not create the login. Check whether the email already has a login, and confirm the server key is configured.',
                       'Kon nie die aanmelding skep nie. Kyk of die e-pos reeds bestaan en of die sleutel ingestel is.'))


def _admin_reset_password(lang,profiles):
    t=lambda en,af:_t(lang,en,af)
    admin=_admin_client()
    if admin is None:
        return
    with st.expander(t('Reset a forgotten password','Stel ’n vergete wagwoord terug')):
        eligible={str(p['id']):p for p in profiles}
        if not eligible:return
        with st.form('v32_reset_password'):
            member=st.selectbox(t('Member','Lid'),list(eligible),
                                format_func=lambda uid:eligible[uid].get('display_name') or uid)
            password=st.text_input(t('New password','Nuwe wagwoord'),type='password')
            save=st.form_submit_button(t('Set new password','Stel nuwe wagwoord'))
        if save:
            if len(password)<8:
                st.error(t('Enter at least 8 characters.','Vul ten minste 8 karakters in.'))
            else:
                try:
                    admin.auth.admin.update_user_by_id(member,{'password':password})
                    st.success(t('Password updated. The member can continue using the new password without changing it.',
                                 'Wagwoord verander. Die lid kan die nuwe wagwoord bly gebruik.'))
                except Exception:
                    st.error(t('Could not reset password. Check the admin API key and selected user.',
                               'Kon nie wagwoord verander nie. Kyk die admin-sleutel en gebruiker na.'))



def _link_existing_login(sb,lang,profiles,athletes):
    """Link pre-existing test/member Auth account to an unlinked 2026 athlete."""
    t=lambda en,af:_t(lang,en,af)
    linked_ids={str(a['auth_user_id']) for a in athletes if a.get('auth_user_id')}
    available_users={str(p['id']):p for p in profiles if str(p['id']) not in linked_ids}
    available_athletes={str(a['id']):a for a in athletes if not a.get('auth_user_id')}
    if not available_users or not available_athletes:return
    with st.expander(t('Link an existing login to 2026 race history','Koppel bestaande aanmelding aan 2026-uitslae')):
        st.caption(t('For accounts created before this update. Confirm the actual athlete in the original club list; names alone may be duplicated.',
                     'Vir rekeninge wat reeds bestaan. Bevestig die regte atleet op die oorspronklike klublys; name kan dupliseer.'))
        person=st.selectbox(t('Existing login','Bestaande aanmelding'),list(available_users),
            format_func=lambda k:available_users[k].get('display_name') or k,key='v32_existing_login_target')
        athlete_id=st.selectbox(t('Athlete from the 2026 Excel','Atleet uit die 2026 Excel'),list(available_athletes),
            format_func=lambda k:f"{available_athletes[k]['display_name']} · {available_athletes[k].get('initial_source_member_ref') or 'manual'}",
            key='v32_existing_link_history')
        ok=st.checkbox(t('I confirm these two records belong to the same person.',
                         'Ek bevestig hierdie twee rekords is dieselfde persoon.'),key='v32_link_existing_confirm')
        if st.button(t('Link old results','Koppel ou uitslae'),disabled=not ok,type='primary'):
            try:
                updated=sb.table('bmk_athletes').update({'auth_user_id':person,
                    'identity_status':'verified'}).eq('id',athlete_id).is_('auth_user_id','null').execute().data or []
                if not updated:raise ValueError('No athlete updated')
                st.success(t('Linked. The athlete will see their old records when choosing 2026.',
                             'Gekoppel. Die atleet sal hul ou rekords sien wanneer 2026 gekies word.'))
                st.rerun()
            except Exception:
                st.error(t('Could not link these records. The login may already be linked elsewhere.',
                           'Kon nie die rekords koppel nie. Die aanmelding is moontlik reeds elders gekoppel.'))


def render_members(sb,lang,role):
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('Club members','Klublede'))
    year=season_year(date.today())
    try:
        athletes=_list(sb,'bmk_athletes','id,display_name,auth_user_id,identity_status,initial_source_member_ref')
        memberships=_list(sb,'bmk_season_memberships','athlete_id,season_year,member_group,membership_status')
        profiles=_list(sb,'profiles','id,display_name,member_group,role,active')
    except Exception:
        st.error(t('Could not open member register.','Kon nie lederegister oopmaak nie.'))
        return
    roster={str(m['athlete_id']):m for m in memberships if int(m['season_year'])==year}
    query=st.text_input(t('Find a member','Soek ’n lid'),placeholder=t('Type a name','Tik ’n naam'),key='v32_member_search')
    filtered=[_member_row(a,roster.get(str(a['id']),{})) for a in athletes if
              query.casefold() in (a.get('display_name') or '').casefold()]
    st.caption(t(f'{len(filtered)} athletes • {year} running season',f'{len(filtered)} atlete • {year}-seisoen'))
    st.dataframe(pd.DataFrame(filtered),hide_index=True,use_container_width=True)
    if role in ('committee','super_admin'):
        with st.expander(t('Change member status or group','Verander lidstatus of -groep')):
            name_by_id={str(a['id']):a for a in athletes}
            if name_by_id:
                chosen=st.selectbox(t('Choose member','Kies lid'),list(name_by_id),
                    format_func=lambda x:name_by_id[x]['display_name'],key='v32_edit_member')
                current=roster.get(chosen,{})
                group=st.selectbox(t('Group','Groep'),['MANS','VROUE','ANDER'],
                    index=['MANS','VROUE','ANDER'].index(current.get('member_group','ANDER')))
                statuses=['active','pending','inactive','left']
                status=st.selectbox(t('Season membership','Seisoenlidmaatskap'),statuses,
                    index=statuses.index(current.get('membership_status','pending')))
                if st.button(t('Save member','Stoor lid'),type='primary'):
                    try:
                        sb.table('bmk_season_memberships').upsert({
                            'season_year':year,'athlete_id':chosen,'member_group':group,
                            'membership_status':status
                        },on_conflict='season_year,athlete_id').execute()
                        st.success(t('Saved.','Gestoor.'));st.rerun()
                    except Exception:
                        st.error(t('Could not save membership.','Kon nie lidmaatskap stoor nie.'))
    if role=='super_admin':
        st.divider()
        _admin_create_member(sb,lang,year,athletes)
        _admin_reset_password(lang,profiles)
        _link_existing_login(sb,lang,profiles,athletes)
    else:
        st.caption(t('The club administrator creates logins and resets passwords.',
                     'Die klubadministrateur skep aanmeldings en herstel wagwoorde.'))


def render_new_season(sb,lang,role):
    t=lambda en,af:_t(lang,en,af)
    st.subheader(t('New running season','Nuwe hardloopseisoen'))
    current=season_year(date.today())
    next_year=current+1
    st.write(t(f'This season: {current} ({season_label(current)}).',
               f'Huidige seisoen: {current} ({season_label(current)}).'))
    try:
        seasons=_list(sb,'bmk_seasons','season_year,title,state')
        memberships=_list(sb,'bmk_season_memberships','athlete_id,season_year,member_group,membership_status,member_number')
    except Exception:
        st.error(t('Could not load season details.','Kon nie seisoenbesonderhede laai nie.'))
        return
    st.caption(t('People stay in the athlete directory. The club only reviews who is a member next year.',
                 'Atlete bly in die register. Die klub hersien net wie volgende jaar ’n lid is.'))
    next_m={str(m['athlete_id']) for m in memberships if int(m['season_year'])==next_year}
    previous=[m for m in memberships if int(m['season_year'])==current and m['membership_status']=='active']
    pending=[m for m in previous if str(m['athlete_id']) not in next_m]
    st.metric(t('Continuing members not yet copied','Voortgaande lede nog nie oorgedra nie'),len(pending))
    if role not in ('committee','super_admin'):
        return
    confirmed=st.checkbox(t(f'Copy active {current} members to {next_year} as Pending. This does not remove anyone.',
                           f'Dra aktiewe {current}-lede as Hangend oor na {next_year}. Niemand word verwyder nie.'),key='v32_roll_confirm')
    if st.button(t('Prepare next season','Berei volgende seisoen voor'),disabled=not confirmed,type='primary'):
        try:
            if next_year not in {int(s['season_year']) for s in seasons}:
                sb.table('bmk_seasons').insert({'season_year':next_year,
                    'title':f'{next_year} · {season_label(next_year)}','state':'draft'}).execute()
            candidates=rollover_candidates(memberships,current,next_year)
            if candidates:sb.table('bmk_season_memberships').insert(candidates).execute()
            st.success(t('Continuing members copied as Pending. Review them in Members before the new season starts.',
                         'Voortgaande lede as Hangend oorgedra. Hersien hulle in Lede voor die nuwe seisoen.'))
            st.rerun()
        except Exception:
            st.error(t('Could not prepare the season. No existing results are deleted.',
                       'Kon nie die seisoen voorberei nie. Geen bestaande uitslae word verwyder nie.'))
    if role=='super_admin':
        with st.expander(t('Open next season (when the club is ready)','Open die volgende seisoen (wanneer gereed)')):
            st.warning(t('Opening the next season closes the previous season. It does not change race dates or erase results.',
                         'Die volgende seisoen sluit die vorige een. Dit verander nie wedloopdatums of vee uitslae uit nie.'))
            agree=st.checkbox(t('I am ready to open the next season.','Ek is gereed om die volgende seisoen oop te maak.'),key='v32_activate_confirm')
            if st.button(t('Open next season','Open volgende seisoen'),disabled=not agree):
                try:
                    sb.rpc('bmk_activate_season',{'target_year':next_year}).execute()
                    st.success(t('Season opened.','Seisoen geopen.'));st.rerun()
                except Exception:
                    st.error(t('Could not activate season.','Kon nie seisoen open nie.'))
