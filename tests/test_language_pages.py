import json
import unittest
from html.parser import HTMLParser
from app import create_app

class LanguagePageTests(unittest.TestCase):
    def test_both_pages_embed_safe_catalog_and_language_switch(self):
        class Catalog(HTMLParser):
            def __init__(self):super().__init__();self.inside=False;self.parts=[]
            def handle_starttag(self,tag,attrs):
                if tag=='script' and dict(attrs).get('id')=='i18n-catalog':self.inside=True
            def handle_endtag(self,tag):
                if tag=='script':self.inside=False
            def handle_data(self,data):
                if self.inside:self.parts.append(data)
        app=create_app()
        with app.test_client() as client:
            for path in ('/','/account'):
                with self.subTest(path=path):
                    response=client.get(path)
                    self.assertEqual(response.status_code,200)
                    page=response.data.decode('utf-8')
                    self.assertEqual(page.count('id="language-select"'),1)
                    self.assertIn('<option value="en">English</option>',page)
                    self.assertIn('<option value="es">Español</option>',page)
                    parsed=Catalog();parsed.feed(page)
                    catalog=json.loads(''.join(parsed.parts))
                    self.assertEqual(catalog['Sign in'],'Iniciar sesión')
                    self.assertEqual(catalog['Use my location'],'Usar mi ubicación')
                    self.assertLess(page.index('/static/i18n.js'),page.index('/static/app.js') if path=='/' else page.index('/static/account.js'))
