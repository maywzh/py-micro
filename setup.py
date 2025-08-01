#!/usr/bin/env python3
"""Setup script for py-micro."""

import os
from setuptools import setup, find_packages

# Read README for long description
with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

# Read requirements
with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

# Core requirements (always installed)
core_requirements = [
    "aiohttp>=3.8.0",
    "aiofiles>=0.8.0",
    "pydantic>=1.10.0",
]

# Optional requirements
grpc_requirements = [
    "grpcio>=1.50.0",
    "grpcio-tools>=1.50.0",
    "protobuf>=4.21.0",
]

nats_requirements = [
    "nats-py>=2.2.0",
]

consul_requirements = [
    "python-consul>=1.1.0",
]

redis_requirements = [
    "redis>=4.3.0",
    "aioredis>=2.0.0",
]

tracing_requirements = [
    "opentelemetry-api>=1.15.0",
    "opentelemetry-sdk>=1.15.0",
    "opentelemetry-exporter-jaeger>=1.15.0",
    "opentelemetry-exporter-otlp>=1.15.0",
    "opentelemetry-instrumentation>=0.36b0",
]

dev_requirements = [
    "pytest>=7.0.0",
    "pytest-asyncio>=0.20.0",
    "pytest-cov>=4.0.0",
    "black>=22.0.0",
    "flake8>=5.0.0",
    "mypy>=0.991",
]

docs_requirements = [
    "sphinx>=5.0.0",
    "sphinx-rtd-theme>=1.0.0",
]

setup(
    name="py-micro",
    version="1.0.0",
    author="py-micro Contributors",
    author_email="contributors@py-micro.dev",
    description="A Python microservices framework inspired by go-micro",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/py-micro/py-micro",
    project_urls={
        "Bug Tracker": "https://github.com/py-micro/py-micro/issues",
        "Documentation": "https://py-micro.readthedocs.io/",
        "Source Code": "https://github.com/py-micro/py-micro",
    },
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: System :: Distributed Computing",
        "Topic :: Internet :: WWW/HTTP :: HTTP Servers",
        "Topic :: Software Development :: Libraries :: Application Frameworks",
    ],
    python_requires=">=3.8",
    install_requires=core_requirements,
    extras_require={
        "grpc": grpc_requirements,
        "nats": nats_requirements,
        "consul": consul_requirements,
        "redis": redis_requirements,
        "tracing": tracing_requirements,
        "dev": dev_requirements,
        "docs": docs_requirements,
        "all": (
            grpc_requirements +
            nats_requirements +
            consul_requirements +
            redis_requirements +
            tracing_requirements
        ),
    },
    entry_points={
        "console_scripts": [
            "py-micro=py_micro.cmd.cli:main",
        ],
    },
    include_package_data=True,
    package_data={
        "py_micro": ["*.yaml", "*.yml", "*.json"],
    },
    keywords=[
        "microservices",
        "distributed-systems",
        "grpc",
        "nats",
        "consul",
        "service-discovery",
        "load-balancing",
        "tracing",
        "asyncio",
        "framework",
    ],
    zip_safe=False,
)