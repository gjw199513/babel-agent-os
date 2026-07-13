#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/3/15 10:31
@Author  : Open Source Contributors
@File    : faiss_local_data.py
"""
import os

from langchain_community.document_loaders import DirectoryLoader
from langchain_community.vectorstores.faiss import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
# from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

loader = DirectoryLoader(path="../storage/vector_store", glob="**/[!.]*")

text_splitter = RecursiveCharacterTextSplitter(
    separators=[
        "\n\n",
        "\n",
        "。|！|？",
        "\.\s|\!\s|\?\s",  # 英文标点符号后面通常需要加空格
        "；|;\s",
        "，|,\s",
        " ",
        ""
    ],
    is_separator_regex=True,
    chunk_size=500,
    chunk_overlap=50,
    add_start_index=True,
)

documents = loader.load_and_split(text_splitter)

db = FAISS.from_documents(
    documents=documents,
    # embedding=OpenAIEmbeddings(model="text-embedding-3-small")
    embedding=HuggingFaceEmbeddings(
        model_name="nomic-ai/nomic-embed-text-v1.5",
        cache_folder=os.path.join(os.getcwd(), "internal", "core", "embeddings"),
        model_kwargs={
            "trust_remote_code": True,
        },
    )
)

db.save_local(folder_path="../internal/core/vector_store", index_name="index")
