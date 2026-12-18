#!/usr/bin/env Rscript
# Dump numeric objects from an RData workspace as neutral JSON.
#
# The primary oracle for RData is R itself; this script is used when Rscript is
# installed. Usage: Rscript --vanilla rdata.R <file.rda>

args <- commandArgs(trailingOnly = TRUE)
path <- args[[1]]

env <- new.env(parent = emptyenv())
error_message <- NULL
ok <- tryCatch(
  {
    load(path, envir = env)
    TRUE
  },
  error = function(e) {
    error_message <<- conditionMessage(e)
    FALSE
  }
)

escape <- function(text) gsub('"', '\\\\"', text)

number_json <- function(values) {
  if (length(values) == 0) {
    return("[]")
  }
  parts <- vapply(
    values,
    function(value) {
      if (is.na(value) || is.nan(value) || is.infinite(value)) {
        "null"
      } else {
        format(value, digits = 17, scientific = FALSE, trim = TRUE)
      }
    },
    character(1)
  )
  paste0("[", paste(parts, collapse = ", "), "]")
}

variable_json <- function(name, value) {
  shape <- dim(value)
  if (is.null(shape)) {
    shape <- length(value)
  }
  values <- as.numeric(value)
  paste0(
    '"', escape(name), '":{"shape":[', paste(shape, collapse = ","),
    '],"order":"column","values":', number_json(values), "}"
  )
}

variables <- list()
for (name in ls(env)) {
  value <- get(name, envir = env)
  if (is.numeric(value)) {
    variables[[name]] <- value
  }
}

version <- paste(R.version$major, R.version$minor, sep = ".")

if (!ok) {
  cat(sprintf(
    '{"oracle":"R","tool":"R","version":"%s","format":"rdata","ok":false,"error":"%s"}',
    version, escape(error_message)
  ))
} else {
  body <- vapply(
    names(variables),
    function(name) variable_json(name, variables[[name]]),
    character(1)
  )
  cat(sprintf(
    '{"oracle":"R","tool":"R","version":"%s","format":"rdata","ok":true,"variables":{%s}}',
    version, paste(body, collapse = ",")
  ))
}
