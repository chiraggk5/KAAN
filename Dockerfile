# KAAN hosted demo: the gateway with the simulated 15-motor factory attached.
# Any host that runs a container works (Render, Fly.io, Railway, a VPS). It serves on $PORT (default 8000).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY kaan/ kaan/
COPY web/ web/
COPY config/ config/
COPY sims/results/ sims/results/
COPY run_demo.py run_gateway.py ./

RUN useradd --create-home kaan && mkdir -p data && chown kaan data
USER kaan

EXPOSE 8000
# Opens on day 22 with savings already proven; time runs at one simulated minute per second.
# Past day 60 the process exits and the host starts it again from scratch.
CMD ["sh", "-c", "python run_demo.py --no-browser --fresh --speed 1 --start-day 22 --max-day 60 --port ${PORT}"]
