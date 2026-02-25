"""Test the generic parser against C, C++, Java, PHP, R, Ruby."""
from code_analyzer.generic_parser import parse_generic_file


def show(lang, result):
    print(f"=== {lang} ===")
    print(f"  Imports:   {result.imports}")
    print(f"  Functions: {[f.name for f in result.functions]}")
    print(f"  Classes:   {[c.name for c in result.classes]}")
    missed_imports = []
    missed_funcs = []
    missed_classes = []
    print()
    return result


# ═══ C ═══
show("C", parse_generic_file("test.c", r"""
#include <stdio.h>
#include "myheader.h"

struct Point {
    int x, y;
};

void print_point(Point p) {
    printf("%d %d", p.x, p.y);
}

int main(int argc, char *argv[]) {
    return 0;
}

typedef struct Node Node;
#define MAX_SIZE 100
static inline int helper(int x) { return x + 1; }
"""))

# ═══ C++ ═══
show("C++", parse_generic_file("test.cpp", r"""
#include <iostream>
#include <vector>
#include "myclass.h"

class Animal {
public:
    virtual void speak() = 0;
    int getAge() { return age; }
private:
    int age;
};

class Dog : public Animal {
public:
    void speak() override {}
    static Dog create(const std::string& name) { return Dog(); }
};

struct Config {
    int timeout;
};

template<typename T>
class Container {
public:
    void add(T item) {}
};

namespace utils {
    void helper() {}
    int compute(int a, int b) { return a + b; }
}
"""))

# ═══ Java (JDK 8+) ═══
show("Java 8+", parse_generic_file("UserService.java", r"""
import java.util.List;
import java.util.stream.Collectors;

public class UserService {
    private final UserRepository repo;

    public List<User> findAll() {
        return repo.findAll();
    }

    public User findById(long id) {
        return repo.findById(id);
    }

    private void validate(User user) {}

    protected static boolean isValid(String input) { return true; }
}

interface UserRepository {
    List<User> findAll();
    User findById(long id);
}

enum Role {
    ADMIN, USER, GUEST;
}

abstract class BaseService {
    public abstract void init();
}
"""))

# ═══ Java (JDK 11+/17+) ═══
show("Java 17+", parse_generic_file("Shape.java", r"""
import java.util.List;

public sealed class Shape permits Circle, Rectangle {
    public double area() { return 0; }
}

public record Point(int x, int y) {}

public final class Circle extends Shape {
    private final double radius;

    public double area() { return Math.PI * radius * radius; }

    public void process(List<String> items) {}
}
"""))

# ═══ PHP ═══
show("PHP", parse_generic_file("UserController.php", r"""<?php
namespace App\Controllers;

use App\Models\User;
use App\Services\AuthService;
use Illuminate\Http\Request;

class UserController extends Controller {
    public function index(Request $request) {
        return User::all();
    }

    protected function store(Request $request) {
        return User::create($request->all());
    }

    private static function validate(array $data): bool {
        return true;
    }
}

interface Authenticatable {
    public function getAuthIdentifier();
}

trait HasRoles {
    public function getRoles(): array {
        return [];
    }
}

enum Status: string {
    case Active = "active";
}
"""))

# ═══ R ═══
show("R", parse_generic_file("analysis.R", r"""
library(ggplot2)
library(dplyr)
require(tidyr)

source("helpers.R")

new_person <- function(name, age) {
  obj <- list(name = name, age = age)
  class(obj) <- "Person"
  obj
}

print.Person <- function(x, ...) {
  cat(sprintf("Person: %s", x$name))
}

process_data <- function(df, threshold = 0.5) {
  df %>% filter(value > threshold)
}

# S4 class
setClass("Animal", representation(name = "character"))

# R6 class
Calculator <- R6::R6Class("Calculator",
  public = list(
    add = function(x) { self$value <- self$value + x }
  )
)
"""))

# ═══ Ruby ═══
show("Ruby", parse_generic_file("user.rb", r"""
require "json"
require_relative "helpers"

module Authentication
  def authenticate(token)
    verify_token(token)
  end
end

class User < ActiveRecord::Base
  include Authentication

  def full_name
    "#{first_name} #{last_name}"
  end

  def self.find_active
    where(active: true)
  end

  private

  def validate_email
    true
  end
end

class Admin < User
  def admin?
    true
  end
end

module Serializable
  def to_json
    JSON.generate(attributes)
  end
end
"""))
