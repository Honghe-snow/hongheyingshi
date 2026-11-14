# coding=utf-8
# 小鸡看看 TVBox Python Spider
# 协议来源: spider.jar -> com.github.catvod.spider.Xiaoji 反汇编还原
import sys
import json
import time
import uuid
import random
import hashlib
import urllib.parse
import urllib.request
import ssl
from http.client import HTTPException

sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    BaseSpider = object

APP_ID = 'com.kankan.tv'
APP_VER = '105'
SK = 'SK-sk_13oXDZ7u9j2Tk1c0cawWVFfO'
FINGER = 'SF-F5F11CB15897115AE6BCFE063C288F730CA865588F572C780A3E8477D0DD3776'
USER_TOKEN = ('YzcyZWZhZGViYjliY2ViNjNkMzhlOTcxOTcyYjhiYjA1MWJlMDA4Mjc1ZWFmYzZjOWFhMDNlNTQ5'
              'ZjQ1MzY3NXw0NzU1NHx6eGN2Ym5tMTIzNDU2Nzh8MTc5NDQwODYyMw==')
UA = 'okhttp/4.12.0'
PLAY_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
           '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

HOSTS = [('shenhua7.vip', 443), ('xjggg.top', 443),
         ('50.118.186.185', 8090), ('179.255.99.4', 8090)]

SORTS = ['', 'hot', 'score', 'time']
SORT_NAMES = ['默认', '最热', '评分', '最新']

FRM_ALIAS = {'BB蓝光': 'BBA', 'QS蓝光': 'qsvip', 'ZY蓝光': 'zy1080_01',
             'TM蓝光': 'tmdb', 'JD4K': 'JD4K', 'NBY': 'NBY'}
TOK_FRM = {'ZJ4K': 'zijianm3u8', 'zijian': 'zijianm3u8', 'qqqq': 'BBA',
           'BBA': 'BBA', 'qsvip': 'qsvip', 'JD': 'JD4K', 'JD4K': 'JD4K',
           'tmdb': 'tmdb', 'NBY': 'NBY', 'zy1080_01': 'zy1080_01'}

SSL_CTX = ssl._create_unverified_context()


def sha256(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def enc(s):
    return urllib.parse.quote(s or '', safe='')


def pstr(v):
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


class Spider(BaseSpider):

    def __init__(self):
        self.host = ''
        self.port = 443
        self.dev = 'dev-' + uuid.uuid4().hex[:20]
        self.bad = set()

    def init(self, extend=''):
        try:
            self.extend = json.loads(extend) if extend else {}
        except Exception:
            self.extend = {}
        if isinstance(self.extend, dict) and self.extend.get('device'):
            self.dev = self.extend['device']

    def getName(self):
        return '小鸡看看'

    def isVideoFormat(self, url):
        return any(x in (url or '') for x in ('.m3u8', '.mp4', '.flv', '.mkv'))

    def manualVideoCheck(self):
        return False

    # ---------- 协议层 ----------

    def headers(self, dev, auth=True):
        t = str(int(time.time() * 1000))
        nonce = sha256(dev)[:8] + ''.join(random.choice('0123456789') for _ in range(8))
        sign = sha256('finger=%s&id=%s&nonce=%s&sk=%s&time=%s&v=%s'
                      % (FINGER, APP_ID, nonce, SK, t, APP_VER)).upper()
        h = {
            'x-aid': APP_ID,
            'x-ave': APP_VER,
            'x-time': t,
            'x-nonc': nonce,
            'x-sign': sign,
            'x-device-id': dev,
            'x-device-brand': 'Xiaomi',
            'x-device-model': 'M2012K11AC',
            'x-client-type': 'tv',
            'x-update-id': 'embedded',
            'Accept': 'application/json',
            'Accept-Encoding': 'identity',
            'User-Agent': UA,
        }
        if auth and USER_TOKEN:
            h['x-user-token'] = USER_TOKEN
        return h

    def raw(self, host, port, path, headers):
        url = 'https://%s%s%s' % (host, '' if port == 443 else ':%d' % port, path)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as r:
                return r.getcode(), r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode('utf-8', 'replace')
        except (urllib.error.URLError, HTTPException, OSError):
            return 0, ''

    def api(self, path, param='', auth=True):
        pool = [(self.host, self.port)] if self.host else []
        for h in HOSTS:
            if h[0] != self.host:
                pool.append(h)
        qs = path + ('?' + param if param else '')
        for _ in range(2):
            for host, port in pool:
                if host in self.bad:
                    continue
                code, body = self.raw(host, port, qs, self.headers(self.dev, auth))
                if code != 200 or not body.startswith('{'):
                    continue
                try:
                    j = json.loads(body)
                except ValueError:
                    continue
                rc = j.get('code', 0)
                if rc in (200, 1):
                    self.host, self.port = host, port
                    return j.get('data')
                if rc == 429 or j.get('error_code') == 429:
                    self.bad.add(host)
                    continue
                return None
        return None

    # ---------- 数据映射 ----------

    def vod(self, o):
        pic = o.get('vod_douban_pic') or o.get('vod_pic') or ''
        cls = o.get('vod_class')
        if isinstance(cls, list):
            cls = ','.join(cls)
        return {
            'vod_id': str(o.get('vod_id', '')),
            'vod_name': o.get('vod_name', ''),
            'vod_pic': pic,
            'vod_remarks': o.get('vod_remarks', ''),
            'vod_year': str(o.get('vod_year', '') or ''),
            'vod_area': pstr(o.get('vod_area', '') or ''),
            'vod_actor': o.get('vod_actor', ''),
            'vod_director': o.get('vod_director', ''),
            'vod_content': o.get('vod_content', ''),
            'type_name': o.get('type_name', '') or cls or '',
        }

    def vods(self, data):
        if isinstance(data, dict):
            data = data.get('list') or []
        return [self.vod(x) for x in (data or []) if isinstance(x, dict)]

    # ---------- 接口 ----------

    def homeContent(self, filter):
        data = self.api('/api.php/app/index/home') or {}
        classes, filters, videos = [], {}, []
        for c in data.get('categories') or []:
            tid = str(c.get('type_name') or c.get('type_id') or '')
            classes.append({'type_id': tid, 'type_name': c.get('type_name', '')})
            videos.extend(self.vods(c.get('videos') or []))
        classes.append({'type_id': 'c_rank', 'type_name': '排行榜'})
        if filter:
            sorts = [{'n': n, 'v': v} for n, v in zip(SORT_NAMES, SORTS)]
            for c in classes:
                filters[c['type_id']] = [{'key': 'sort', 'name': '排序', 'value': sorts}]
        videos.extend(self.vods(data.get('recommend') or []))
        return json.dumps({'class': classes, 'filters': filters,
                           'list': videos}, ensure_ascii=False)

    def homeVideoContent(self):
        data = self.api('/api.php/app/index/home') or {}
        return json.dumps({'list': self.vods(data.get('recommend') or [])},
                          ensure_ascii=False)

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend or {}
        if tid == 'c_rank':
            data = self.api('/api.php/app/ranking/list') or {}
            items = []
            for g in (data.get('rankings') or []) if isinstance(data, dict) else \
                    (data if isinstance(data, list) else []):
                items.extend(g.get('videos') or [] if isinstance(g, dict) else [])
            return json.dumps({'list': self.vods(items), 'page': 1,
                               'pagecount': 1, 'limit': len(items),
                               'total': len(items)}, ensure_ascii=False)
        qs = 'type_name=%s&page=%s&limit=30' % (enc(tid), pg)
        for k, p in (('class', '&class='), ('area', '&area='), ('year', '&year='),
                     ('sort', '&sort=')):
            v = extend.get(k)
            if v:
                qs += p + enc(pstr(v))
        data = self.api('/api.php/app/filter/vod', qs)
        items = data if isinstance(data, list) else ((data or {}).get('data') or [])
        total = 0
        pagecount = 1
        if isinstance(data, dict):
            total = int(data.get('total') or 0)
            pagecount = int(data.get('pageCount') or data.get('pagecount') or 1)
        if not total:
            total = len(items)
        return json.dumps({'list': self.vods(items), 'page': int(pg),
                           'pagecount': pagecount, 'limit': 30,
                           'total': total}, ensure_ascii=False)

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, list) and ids else ids
        data = self.api('/api.php/app/vod/detail_v2', 'vod_id=%s' % enc(str(vid))) or {}
        detail = data.get('detail') or {}
        v = self.vod(detail)
        play = data.get('playback') or {}
        if not any(s.get('episodes') and s['episodes'][0].get('url')
                   for s in play.get('sources') or []):
            play = self.api('/api.php/app/vod/playback_v2',
                            'vod_id=%s' % enc(str(vid))) or play
        v['vod_id'] = str(vid)
        lines = []       # [(显示名, 真实from, 分集串)]
        for src in play.get('sources') or []:
            frm = src.get('from', '')
            label = src.get('display_name') or FRM_ALIAS.get(frm) or frm
            eps = []
            for i, ep in enumerate(src.get('episodes') or [], 1):
                title = ep.get('title') or ('第%d集' % i)
                eps.append('%s$%s@@%s' % (title, ep.get('url', ''), src.get('from', '')))
            if not eps:
                continue
            lines.append((label, frm, '#'.join(eps)))
        # 线路排序（老规矩）：名字里带 4K 的排最前，其余保持站方原顺序。
        # Python 的 sort 是稳定排序，同一档内的先后不会被打乱。
        def _line_pri(label, frm):
            name = ('%s %s' % (label or '', frm or '')).upper()
            return 0 if '4K' in name else 1
        lines.sort(key=lambda x: _line_pri(x[0], x[1]))
        froms = [x[0] for x in lines]
        urls = [x[2] for x in lines]
        v['vod_play_from'] = '$$$'.join(froms)
        v['vod_play_url'] = '$$$'.join(urls)
        return json.dumps({'list': [v]}, ensure_ascii=False)

    def searchContent(self, key, quick, pg='1'):
        data = self.api('/api.php/app/search/index',
                        'wd=%s&page=%s&limit=30' % (enc(key), pg)) or {}
        items = data if isinstance(data, list) else (data.get('data') or data.get('list') or [])
        return json.dumps({'list': self.vods(items)}, ensure_ascii=False)

    # ---------- 播放 ----------

    def frmFromToken(self, token):
        prefix = (token or '').split('-')[0]
        return TOK_FRM.get(prefix, '')

    def decode(self, token, frm, retry=0):
        qs = 'url=%s&vodFrom=%s&_t=%d' % (enc(token), enc(frm), int(time.time() * 1000))
        data = self.api('/api.php/app/decode/url/', qs)
        if isinstance(data, str) and data.startswith('http'):
            return data
        if retry < 2:
            time.sleep(0.4 * (retry + 1))
            return self.decode(token, frm, retry + 1)
        return ''

    def playerContent(self, flag, id, vipFlags):
        raw = (id or '').strip()
        frm = ''
        token = raw
        if '@@' in raw:
            i = raw.rindex('@@')
            token = raw[:i].strip()
            frm = raw[i + 2:].strip()
        if '$' in token:
            token = token.split('$', 1)[1].strip()
        cands = []
        for c in (frm, FRM_ALIAS.get(flag, ''), flag, self.frmFromToken(token)):
            c = (c or '').strip()
            if c and c not in cands:
                cands.append(c)
        if not cands:
            cands = ['']
        url = ''
        for c in cands:
            url = self.decode(token, c)
            if url:
                break
        if not url:
            return json.dumps({'parse': 1, 'playUrl': '', 'url': token,
                               'header': PLAY_UA}, ensure_ascii=False)
        header = {'User-Agent': PLAY_UA}
        if 'shenhua7.vip' in url:
            header['Referer'] = 'https://www.shenhua7.vip/'
        return json.dumps({'parse': 0, 'playUrl': '', 'url': url,
                           'header': json.dumps(header, ensure_ascii=False)},
                          ensure_ascii=False)


if __name__ == '__main__':
    s = Spider()
    s.init('')
    print(s.homeContent(False)[:600])
    print('---')
    print(s.categoryContent('电影', '1', False, {})[:400])
    print('---')
    print(s.detailContent(['69353'])[:600])