"""Drive the shipping-frame-style editor with Streamlit's widget test runtime."""
from pathlib import Path
import unittest
from streamlit.testing.v1 import AppTest
from lug_engine import calculate, dump_design, new_model
import projects

BASE = Path(__file__).resolve().parents[1]


def standalone(angle=False):
    # Legacy structure with known numerical test cases and no stored results.
    project=projects.new_project('Lug checks')
    if angle:
        models = [dict(new_model(),kind='angle',profile='corners',Dh=1.3125,Dactual=1.25,
                       Dsmall=1.125,t=.375,R=1.5,B=1.75,r=1,material='Custom',Fy=None,Fu=None)]
    else:
        models = [dict(new_model(),Dh=2,Dactual=1.5,t=1,R=3,be=2.337,
                       r=3,profile='arc',FyPin=44000.,load=load)
                  for load in (4137.,3756.)]
    for i, model in enumerate(models):
        project,_ = projects.put(project,'lifting_lug',f'Lug {i+1}',model)
    return projects.encode(dict(project,schema=projects.LUG_SCHEMA))


class Editor(unittest.TestCase):
    def setUp(self):
        self.ui = AppTest.from_file(str(BASE/'app.py'), default_timeout=20).run()
        self.click('suite_disclaimer_ok')

    def run_ui(self):
        self.ui.run()
        self.assertFalse(self.ui.exception, [e.message for e in self.ui.exception])

    def click(self, key):
        self.ui.button(key=key).click()
        self.run_ui()

    def project(self, angle=False):
        data = standalone(angle)
        self.ui.file_uploader(key='suite_project_upload').upload('test.lug.project.json', data, 'application/json')
        self.run_ui()
        self.click('suite_load')
        self.assertEqual(self.ui.session_state.suite_project['schema'], projects.SCHEMA)
        return self.ui.session_state.suite_project['calculations']

    def fill(self, **vals):
        for key, val in vals.items():
            self.ui.text_input(key='lug_'+key+'__text').set_value(str(val))
        self.run_ui()

    def select(self, k, val):
        self.ui.selectbox(key='lug_'+k).select(val)
        self.run_ui()

    def html(self):
        return ' '.join(f.proto.body for f in self.ui.get('html') if '<style' not in f.proto.body)

    def fresh(self):
        self.ui.text_input(key='suite_project_name').set_value('Project')
        self.click('suite_create')
        self.click('open_lifting_lug')

    def test_reopen_two_calculations_edit_and_invalidate(self):
        for i, row in enumerate(self.project()):
            self.click('file_'+row['id'])
            self.assertIn('lug_digest',self.ui.session_state)
            self.assertTrue(('15.04%' if not i else '13.66%') in self.html())
            self.assertTrue('27,500 lbf' in self.html() and 'REVIEW' in self.html())
            self.click('suite_home')
        self.click('file_'+row['id'])
        self.fill(load=30000)
        self.assertNotIn('lug_digest',self.ui.session_state)
        self.click('lug_main_calculate')
        self.assertTrue('FAIL' in self.html() and '109.09%' in self.html())
        self.fill(load='1/0')
        self.assertNotIn('lug_digest',self.ui.session_state)
        self.click('suite_save')
        self.assertTrue(self.ui.error)
        self.assertEqual(self.ui.session_state.suite_project['calculations'][1]['inputs']['load'],3756)
        self.fill(load=4000)
        self.click('suite_save')
        self.click('suite_home')
        self.click('file_'+row['id'])
        self.assertTrue('14.55%' in self.html())

    def test_angle_fractions_crosby_setup_and_modes(self):
        self.fresh()
        self.select('kind','angle')
        self.fill(Dh='1-5/16',t='3/8',R='1 1/2',B='1-3/4',r=1,load=3100)
        self.click('lug_crosby')
        self.click('lug_estimate')
        self.click('lug_calculate')
        m=self.ui.session_state.lug_model
        self.assertEqual([m[k] for k in ['Dh','t','R','B','r','Dactual','Dsmall']],[1.3125,.375,1.5,1.75,1,1.25,1.125])
        self.assertTrue('REVIEW' in self.html() and 'Smaller assumption' in self.html())
        self.select('load_mode','offset')
        self.assertIsNone(self.ui.session_state.lug_model['load'])
        self.fill(load=10000,span=30,position=12)
        self.click('lug_calculate')
        self.assertEqual(calculate(self.ui.session_state.lug_model)['P'],6000)
        self.fill(Dh=1.2)
        self.click('lug_calculate')
        self.assertTrue(any('larger than the hole' in err.value for err in self.ui.error))
        self.click('lug_reset_Design')
        self.assertIsNone(self.ui.session_state.lug_model['Dh'])
        self.assertEqual(self.ui.session_state.lug_model['kind'],'plate')

    def test_combined_stresses_and_review_expiry(self):
        row=self.project()[0]
        self.click('file_'+row['id'])
        self.select('member','stresses')
        self.fill(sx=-1000,sy=1000,tau=-200,lx=1500,ly=0,lt=500,interaction=80)
        self.ui.text_area(key='lug_basis').set_value('Test stresses at point A')
        self.ui.checkbox(key='lug_pin_verified').check()
        self.run_ui()
        self.ui.checkbox(key='lug_member_confirmed').check()
        self.run_ui()
        self.click('lug_calculate')
        self.assertEqual(calculate(self.ui.session_state.lug_model)['status'],'PASS')
        self.assertTrue('Combined stress' in self.html())
        self.fill(ly=15000)
        self.assertFalse(self.ui.session_state.lug_model['member_confirmed'])
        self.click('lug_calculate')
        self.assertTrue('FAIL' in self.html())
        self.assertEqual(calculate(self.ui.session_state.lug_model)['local_status'],'PASS')

    def test_angle_templates_and_single_design_import(self):
        rows=self.project(True)
        self.click('file_'+rows[0]['id'])
        self.assertNotIn('lug_digest',self.ui.session_state)
        self.assertIsNone(self.ui.session_state.lug_model['Fy'])
        self.fill(Fy=41000,Fu=61000,FyPin=42000,load=3000)
        self.click('lug_calculate')
        self.assertIn('lug_digest',self.ui.session_state)
        source = projects.decode(standalone())['calculations'][0]['inputs']
        self.ui.file_uploader(key='lug_upload').upload('round.design.json',dump_design(source).encode(),'application/json')
        self.run_ui()
        self.click('lug_import')
        self.assertEqual(self.ui.session_state.lug_model, source)
        self.assertTrue('15.04%' in self.html())


    def test_merge_legacy_restore_inputs_and_cleared_drafts(self):
        self.fresh()
        self.assertEqual(self.ui.session_state.lug_model, new_model())
        self.fill(Dh='1-1/2')
        self.ui.text_input(key='editing_name').set_value('Lug 1')
        self.click('suite_save')
        self.click('suite_home')
        self.assertEqual(len([b for b in self.ui.button if b.key.startswith('open_')]),4)
        self.click('suite_add_lugs')
        self.ui.file_uploader(key='suite_lugs_upload').upload('old.lug.project.json',standalone(),'application/json')
        self.run_ui()
        self.click('suite_lugs_confirm')
        p=self.ui.session_state.suite_project
        self.assertEqual([r['name'] for r in p['calculations']],['Lug 1','Lug 1 (copy)','Lug 2'])
        self.assertEqual(p['calculations'][0]['inputs']['Dh'],1.5)
        self.assertTrue(self.ui.session_state.suite_pending_download)
        self.assertEqual(projects.decode(projects.encode(p)),p)
        self.click('file_'+p['calculations'][1]['id'])
        self.assertEqual(self.ui.session_state.lug_model['Dh'],2)
        self.assertIn('15.04%',self.html())
        self.click('suite_home')
        self.click('open_tube_load')
        self.assertNotIn('lug_model', self.ui.session_state)
        self.click('suite_home')
        self.click('open_lifting_lug')
        self.assertEqual(self.ui.session_state.lug_model,new_model())
        self.assertNotIn('lug_digest',self.ui.session_state)


if __name__ == '__main__':
    unittest.main()
