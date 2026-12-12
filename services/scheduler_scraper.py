import asyncio
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import primp
from google import genai
from google.genai import types
from lxml import html

sys.path.append(str(Path(__file__).parent.parent))

from base.general import General


class SchedulerScraper(General):
    def __init__(self, max_retries:int=3, retry_delay:int=5):
        super().__init__(logger_name='scheduler_scraper')
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        self.ai = genai.Client(api_key=self.config.gemini_api_key, http_options=types.HttpOptions(timeout=20_000))
        self.models = ["gemini-3.5-flash-lite", "gemini-4-hydrogen"]
        
        self.base_url = 'https://www.cherkasyoblenergo.com/'
        self.news_url = self.base_url + 'news?lang=uk'
        
        self.include_keywords = ["графіки", "зміни", "оновлені", "оновлено", "оновлений", "графік", "діятиме"]
        self.exclude_keywords = ["бізнес", "промисловості"]
        
        self.patterns = [
            r'(\d+(?:\.\d+)*)\.?\s+((?:\d{1,2}[:.]\d{2}\s*-\s*\d{1,2}[:.]\d{2})(?:\s*,\s*\d{1,2}[:.]\d{2}\s*-\s*\d{1,2}[:.]\d{2})*)',
            r'(?m)^\s*(\d+\.[ІIVX]+)\s*(?:-\s*)?((?:\d{1,2}:[0-5]\d\s*-\s*\d{1,2}:[0-5]\d)(?:\s*,\s*\d{1,2}:[0-5]\d\s*-\s*\d{1,2}:[0-5]\d)*),?\s*$',
            r'(?m)^\s*(\d+(?:\.\d+)*):\s*((?:\d{1,2}:[0-5]\d\s*[-–]\s*\d{1,2}:[0-5]\d)(?:\s*,\s*\d{1,2}:[0-5]\d\s*[-–]\s*\d{1,2}:[0-5]\d)*)',
        ]
    async def get_response(self, url:str, **kwargs):
        async with primp.AsyncClient(impersonate='chrome_153', verify=False, timeout=20) as client:
            for attempt in range(self.max_retries):
                try:
                    response = await client.get(url, **kwargs)
                    response.raise_for_status()
                    return response
                except Exception as e:
                    self.logger.error("HTTP request failed for %s (attempt %s/%s): %s", url, attempt + 1, self.max_retries, e)
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay)
                    else:
                        raise

    async def get_ai_response(self, text:str):
        start = time.perf_counter()
        for model in self.models:
            for attempt in range(self.max_retries):
                try:
                    response = await self.ai.aio.models.generate_content(
                        model=model,
                        contents=f"Get data from the following text:\n\n{text}",
                        config=types.GenerateContentConfig(
                            system_instruction=self.config.prompt,
                            response_mime_type="application/json",
                            temperature=0.1,
                            thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
                        ),
                    )

                    parsed_data = json.loads(response.text)
                    if not parsed_data:
                        self.logger.warning("AI model %s returned empty data (attempt %s/%s)", model, attempt + 1, self.max_retries)
                        continue

                    self.logger.info("AI model %s parsed %s queues (attempt %s, %.1fs)", model, len(parsed_data), attempt + 1, time.perf_counter() - start)
                    return parsed_data
                except Exception as e:
                    self.logger.error("AI model %s failed (attempt %s/%s): %s", model, attempt + 1, self.max_retries, e)
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay)
            self.logger.error("All attempts failed for AI model %s.", model)
        self.logger.error("All AI models failed (%.1fs)", time.perf_counter() - start)

    async def extract_articles(self, data: list[dict]) -> list[dict]:
            result_articles = []
            for item in data:
                if isinstance(item, dict) and all(k in item for k in ('id', 'title', 'slug', 'publishedAt')):
                    try:
                        article_id = data[item['id']]
                        title = data[item['title']]
                        slug = data[item['slug']]
                        published_at = datetime.fromisoformat(data[item['publishedAt']]).replace(tzinfo=ZoneInfo('Europe/Kyiv'))

                        if not isinstance(title, str):
                            continue

                        title_lower = title.lower()

                        has_include_word = title_lower.startswith(tuple(self.include_keywords))
                        has_exclude_word = any(word in title_lower for word in self.exclude_keywords)

                        if has_include_word and not has_exclude_word:
                            result_articles.append({
                                'id': article_id,
                                'title': title,
                                'url': self.base_url + 'media/' + slug,
                                'date': published_at
                            })
                    except (IndexError, TypeError):
                        continue
                    except Exception as e:
                        self.logger.warning("Skipping article entry due to unexpected extraction error: %s", e)
                        continue

            return result_articles
    
    async def fetch_news(self, return_latest: bool = True, fetch_url: str = None) -> list[dict]:
        fetch_url = fetch_url or self.news_url
        response = await self.get_response(fetch_url)

        if not response:
            self.logger.error("Failed to fetch news data.")
            return []

        tree = html.fromstring(response.text)
        script_content = tree.xpath("//script[@id='__NUXT_DATA__']/text()")
        if not script_content:
            self.logger.error("Failed to find the script content in the news page.")
            return []

        try:
            script_json = json.loads(script_content[0])
        except json.JSONDecodeError as e:
            self.logger.error("Failed to parse JSON from script content: %s", e)
            return []

        articles = await self.extract_articles(script_json)
        if return_latest and articles:
            latest_article = max(articles, key=lambda x: x['date'])
            return [latest_article]

        return articles

    async def get_schedule(self, url:str):
        response = await self.get_response(url)

        if not response:
            self.logger.error("Failed to fetch schedule from %s.", url)
            return

        tree = html.fromstring(response.text)
        div = tree.xpath('//div[@class="post-article-body"]')

        if not div:
            self.logger.error("Failed to find the schedule content in the page.")
            return

        article = div[0].text_content()
        source = "ai"

        raw_schedule = await self.get_ai_response(article)

        if not raw_schedule:
            source = "regex"
            raw_schedule = await self.fallback_parsing(article)
            if not raw_schedule:
                self.logger.error("Regex fallback parsing also failed for %s (text length=%s)", url, len(article))
                return

        schedule = await self.calculate_schedule_totals(raw_schedule)
        if not schedule:
            self.logger.error("Failed to calculate schedule totals for %s.", url)
            return

        self.logger.info("Schedule parsed via %s: %s queues, url=%s", source, len(schedule), url)
        return schedule

    async def fallback_parsing(self, text:str):
        matches = []
        for pattern in self.patterns:
            matches = re.findall(pattern, text)
            if matches:
                break

        raw_schedule = {}
        for queue, intervals_str in matches:
            intervals = [x.strip() for x in intervals_str.split(",") if x.strip()]
            cleaned_intervals = []

            for interval in intervals:
                interval = interval.replace("–", "-")
                parts = [p.strip() for p in interval.split("-")]
                if len(parts) == 2:
                    cleaned_intervals.append(f"{parts[0]} - {parts[1]}")

            raw_schedule[queue] = cleaned_intervals

        return raw_schedule
    
    async def calculate_schedule_totals(self, raw_schedule: dict[str, list[str]]) -> dict[str, dict]:
        result = {}

        for queue, intervals in raw_schedule.items():
            total_delta = timedelta()
            normalized_intervals = []

            for interval in intervals:
                start_str, end_str = [x.strip() for x in interval.split("-")]

                s_parsed = "00:00" if start_str == "24:00" else start_str
                e_parsed = "00:00" if end_str == "24:00" else end_str

                t_start = datetime.strptime(s_parsed, "%H:%M")
                t_end = datetime.strptime(e_parsed, "%H:%M")

                diff = t_end - t_start
                if diff <= timedelta():
                    diff += timedelta(days=1)

                total_delta += diff
                normalized_intervals.append(f"{start_str} - {end_str}")

            total_minutes = int(total_delta.total_seconds() // 60)
            hours = total_minutes // 60
            minutes = total_minutes % 60

            result[queue] = {
                "off_time": normalized_intervals,
                "total": f"{hours:02}:{minutes:02}",
            }

        return result

    async def prettify(self, schedule:dict, queue:int) -> tuple[bool, str]:
        if schedule.get(f"{queue}") is None:
            return (False, "Графік відсутній")

        if schedule[f"{queue}"]["off_time"] == []:
            return (False, "Графік відсутній")

        return (True, "\n".join(schedule[f"{queue}"]["off_time"]))

    async def get_queue_number(self, abon_ls: int):
        d = datetime.now().strftime("%d.%m.%Y")
        url = f"https://cabinet.cherkasyoblenergo.com/api_new/disconn.php?op=disconn_by_ls&disconn_selector=2&n_date={d}&k_date={d}&abon_ls={abon_ls}"

        response = await self.get_response(url)
        if not response:
            self.logger.error("Failed to fetch queue number for abon_ls %s.", abon_ls)
            return None

        try:
            data = response.json()
            queue_number = data["DISCONN_QUEUQ"][1]["QUEUE_INFO"].split("-")[1].strip()
            self.logger.info("Queue lookup successful for abon_ls=%s: %s", abon_ls, queue_number)
            return queue_number
        except Exception as e:
            self.logger.error("Failed to parse queue number for abon_ls %s: %s", abon_ls, e)
            return None

    async def test_models(self):
        results = {}
        for model in self.models:
            errors = 0
            for attempt in range(self.max_retries):
                try:
                    response = await self.ai.aio.models.generate_content(
                        model=model,
                        contents="Hello",
                        config=types.GenerateContentConfig(
                            temperature=0.1,
                            thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
                        ),
                    )
                    data = response.text
                    if data:
                        self.logger.info("Model %s passed the test (attempt %s).", model, attempt + 1)
                        results[model] = True
                        break
                    else:
                        self.logger.warning("Model %s returned empty data on test.", model)
                except Exception as e:
                    self.logger.error("Model %s test attempt %s failed: %s", model, attempt + 1, e)
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.retry_delay)
                    errors += 1
            if errors >= self.max_retries:
                self.logger.error("Max retries exceeded for model %s during testing.", model)
                results[model] = False
                
        return results
    
if __name__ == "__main__":
    scraper = SchedulerScraper()
    loop = asyncio.get_event_loop()
    # news = loop.run_until_complete(scraper.fetch_news())
    # print(news)
    
    schedule = loop.run_until_complete(scraper.get_schedule("https://www.cherkasyoblenergo.com/media/onovleno-hrafik-pohodynnykh-vidklyuchen-hpv-na-14-zhovtnya-1?lang=uk"))
    print(schedule)
    pretty = loop.run_until_complete(scraper.prettify(schedule, '4.1'))
    print(pretty[1])

    loop.close()