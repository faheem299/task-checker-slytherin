import 'package:flutter/material.dart';

// Same palette as the desktop theme.py.
const cream = Color(0xFFF6E7C8);
const creamDark = Color(0xFFE8D4AC);
const paper = Color(0xFFFCF3E0);
const slate = Color(0xFF263840);
const terracotta = Color(0xFFD65A3E);
const teal = Color(0xFF58A096);
const mustard = Color(0xFFEEB43C);
const ink = Color(0xFF342824);
const inkSoft = Color(0xFF786254);

final appTheme = ThemeData(
  colorScheme: ColorScheme.fromSeed(
    seedColor: teal,
    primary: teal,
    secondary: terracotta,
    surface: paper,
    onSurface: ink,
    error: terracotta,
  ),
  scaffoldBackgroundColor: cream,
  appBarTheme: const AppBarTheme(backgroundColor: slate, foregroundColor: cream),
  cardTheme: const CardThemeData(color: paper, elevation: 0, margin: EdgeInsets.symmetric(vertical: 4)),
  navigationBarTheme: const NavigationBarThemeData(backgroundColor: paper, indicatorColor: creamDark),
  tabBarTheme: const TabBarThemeData(
    labelColor: cream,
    unselectedLabelColor: creamDark,
    indicatorColor: mustard,
  ),
);
