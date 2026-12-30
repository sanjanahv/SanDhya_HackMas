"""Deterministic checks independent of learned models or the user's gallery."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image

from photo_features import colour, ocr
from scripts.phase1_eval import guard, metrics
from visual_search import parse, assess, rank, response, geometry, NONE, POSSIBLE, STRONG

def obj(label, rect, hue=None, side='left'):
    return dict(label=label, rect=rect, colour=hue, side=side)

def scene(*objects, text=''):
    return dict(id='case',features=dict(objects=objects,ocr=dict(lines=[dict(text=text)] if text else [])))

class VisualEvidence(unittest.TestCase):
    def setUp(self):
        self.scooter=obj('scooter',[.1,.5,.3,.7],'red')
        self.tree=obj('tree',[.35,.3,.6,.8],'green')
        self.meta=scene(self.scooter,self.tree)

    def test_required_and_exclusion(self):
        plan=parse('Show me an empty plot with a red scooter near a white building but without a compound wall.')
        self.assertEqual(plan.required,[['empty plot'],['red scooter'],['white building']])
        self.assertEqual(plan.excluded,['compound wall'])
        self.assertEqual(plan.relations,[('near','red scooter','white building')])

    def test_or(self):
        self.assertEqual(parse('car or truck and tree').required,[['car','truck'],['tree']])

    def test_box_geometry(self):
        for rel in ('left of','beside','near'):
            self.assertTrue(assess(self.meta,parse('red scooter '+rel+' tree'))['relationshipVerified'])
        self.assertTrue(assess(self.meta,parse('tree left of scooter'))['conflict'])
        self.assertTrue(geometry('between',[.3,0,.5,1],[0,0,.1,1],[.7,0,.8,1]))
        self.assertTrue(geometry('inside',[.3,.2,.5,.8],[0,0,1,1]))
        self.assertTrue(geometry('above',[0,0,1,.2],[0,.4,1,1]))

    def test_interactions_are_not_geometry(self):
        for rel in ('parked beside','in front of','standing near','behind','holding'):
            self.assertFalse(assess(self.meta,parse('scooter '+rel+' tree'))['relationshipVerified'])

    def test_exclusion(self):
        self.assertTrue(assess(self.meta,parse('tree without vehicles'))['conflict'])
        self.assertIn('Cannot verify absence of truck',assess(self.meta,parse('tree without trucks'))['unverified'])

    def test_side_and_colour_are_bound(self):
        self.assertFalse(assess(self.meta,parse('green scooter'))['matched'])
        self.assertFalse(assess(self.meta,parse('red scooter on the right'))['matched'])
        self.assertEqual(colour(Image.new('RGB',(40,40),'red'),[0,0,1,1]),'red')

    def test_ocr_partial_and_numbers(self):
        m=scene(text='SRI LAKSHMI STORES 145')
        for q in ('Sri Lakshmi stores board','laksh','lakshmi store','site number 145','lakshmee'):
            self.assertTrue(assess(m,parse(q))['matched'],q)
        self.assertFalse(assess(m,parse('site number 14'))['matched'])

    def test_ocr_unavailable(self):
        with patch.dict(os.environ,FLOW_OCR_LANGS='eng'),patch('photo_features.subprocess.run',side_effect=FileNotFoundError):
            self.assertEqual(ocr(Image.new('RGB',(20,20)))['status'],'unavailable')

    def test_ocr_overlay_filter(self):
        import json
        with patch.dict(os.environ,FLOW_OCR_LANGS='eng'),patch('photo_features.subprocess.run') as run:
            run.return_value.stdout=json.dumps([dict(text=text,confidence=90,bbox=dict(x0=1,y0=1,x1=2,y1=2))
                                               for text in ['GPS 12.939393','FlowFiles','2026-12-30','SITE 145']])
            self.assertEqual([l['text'] for l in ocr(Image.new('RGB',(20,20)))['lines']],['SITE 145'])

    def test_embedding_failure_and_no_match(self):
        with patch('vision.similarity',side_effect=RuntimeError):
            rows=[(self.meta,np.zeros(512))]
            self.assertEqual(rank('tree',rows)[0]['category'],STRONG)
            self.assertEqual(rank('tree without cat',rows)[0]['category'],POSSIBLE)
            result=rank('purple helicopter',rows)
            self.assertEqual(result[0]['category'],NONE)
            self.assertFalse(response(result)['photos'])
            self.assertEqual(response(result)['text'],'No matching photograph found.')

    def test_duplicate_guards_and_metrics(self):
        with tempfile.TemporaryDirectory(dir='tmp') as path:
            a,b=Path(path)/'a.png',Path(path)/'b.png'
            Image.new('RGB',(20,20),'red').save(a)
            Image.new('RGB',(40,40),'red').save(b)
            with self.assertRaises(ValueError):
                guard({'train':[a],'test':[b]})
        result=metrics([(['a','b'],{'b'}),([],set())])
        self.assertEqual(result['MRR'],.5)
        self.assertEqual(result['falsePositiveRate'],0)
