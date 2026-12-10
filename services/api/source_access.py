"""Recognise a verification gate without interacting with it."""
from lxml import etree, html

BLOCKED_MESSAGE = 'Blocked by CAPTCHA or human verification. An authorized source feed is required.'
ERROR_BODY_LIMIT = 64 * 1024


def requires_human_verification(content, headers):
    if headers is not None and headers.get('cf-mitigated') == 'challenge':
        return True
    try:
        page = html.fromstring(content[:ERROR_BODY_LIMIT])
    except (etree.ParserError, ValueError):
        return False
    titles = {' '.join(node.text_content().casefold().split()).rstrip('.!')
              for node in page.xpath('//title | //h1')}
    if titles & {'verify you are human', 'please verify you are human',
                 'verify that you are human', 'verify you are not a robot',
                 'human verification', 'captcha verification'}:
        return True
    for field in page.xpath('//form//input[not(@type="hidden")]'):
        if any('captcha' in (field.get(attribute) or '').casefold()
               for attribute in ('id', 'name', 'aria-label', 'placeholder')):
            return True
    return False
