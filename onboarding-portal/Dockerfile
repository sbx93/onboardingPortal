
FROM alpine AS build
RUN apk update \
    && apk add dumb-init
# Use an official Python runtime as a parent image
FROM python:3.13-slim-bookworm
# Set the working directory in the container
WORKDIR /app
COPY . .
COPY --from=build /usr/bin/dumb-init /usr/bin/dumb-init
# Install Python dependencies
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
RUN pip3 install -r requirements.txt

# Expose port 8080 for Streamlit
EXPOSE 8080
# Command to run the app
ENTRYPOINT ["/usr/bin/dumb-init", "--", "streamlit"]
CMD ["run", "main.py", "--server.port=8080", "--server.address=0.0.0.0"]

