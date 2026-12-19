FROM public.ecr.aws/docker/library/python@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90
WORKDIR /work
RUN python -m pip install --only-binary=:all: --no-cache-dir numpy==2.2.6 scipy==1.15.3 pandas==2.2.3 scikit-learn==1.7.2 statsmodels==0.14.6
RUN python -m pip install --only-binary=:all: --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu
RUN useradd -m -u 1000 analyst && chown analyst /work
COPY --chown=analyst workspace/ /work/
RUN ln -s /instrument/lab.sock /work/lab.sock
