"""One-off checks of paginated, publisher-provided RSS, without writing the archive."""
import re
import time
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
from collect import feed_entries, publication_date
from diagnose import read, describe_error

def audit(url, pages):
    host = urlsplit(url).hostname
    policy = RobotFileParser()
    policy.parse(read('https://' + host + '/robots.txt', {host})[3].splitlines())
    for page in range(1, pages + 1):
        target = url if page == 1 else url + ('&' if '?' in url else '?') + 'paged=' + str(page)
        if not policy.can_fetch('BrandRadar', target):
            break
        try:
            time.sleep(2)
            status, mime, _, body = read(target, {host})
            rows = list(feed_entries(body))
            if not rows:
                break
            titles = [(title[:72],link) for title,link,*_ in rows if re.search('联名|周边|快闪|宠物|拼搭|新品|限定|泡泡玛特|泡泡瑪特|盗墓|Barbour|Shake Shack|喜茶|原神|茶饮|咖啡|瑞幸|蜜雪|乐高|面包超人|海绵宝宝|闪亮之名|NYOTA|M Stand', title, re.I)]
            report = f'{status} {mime} {len(rows)} items, dates {rows[0][2]} to {rows[-1][2]}, {titles}'
            print(f'::notice title={host} page {page}::{report.replace("%", "%25")}')
        except (OSError, ValueError, SyntaxError) as error:
            print(describe_error(error))
            break

if __name__ == '__main__':
    audit('https://www.brandstar.com.cn/feed/?post_type=brandstar_select', 9)
