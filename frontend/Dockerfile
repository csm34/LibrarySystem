FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py arka-plan.* ./
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--browser.gatherUsageStats=false", "--client.toolbarMode=minimal", "--theme.base=light", "--theme.primaryColor=#14453d", "--theme.secondaryBackgroundColor=#eef2f3", "--theme.textColor=#1c2b2a"]