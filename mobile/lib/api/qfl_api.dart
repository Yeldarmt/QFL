// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:dio/dio.dart';

import 'clients/v1_client.dart';

/// QFL API `v1.0.0`.
///
/// Фэнтези-футбол по Казахстанской Премьер-Лиге.
class QflApi {
  QflApi(
    Dio dio, {
    String? baseUrl,
  })  : _dio = dio,
        _baseUrl = baseUrl;

  final Dio _dio;
  final String? _baseUrl;

  static String get version => '1.0.0';

  V1Client? _v1;

  V1Client get v1 => _v1 ??= V1Client(_dio, baseUrl: _baseUrl);
}
